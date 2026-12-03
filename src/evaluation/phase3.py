"""Versioned evaluation for the three successful pilot models.

Prepare offline; execute only after the frozen three-task benchmark gate passes.
Legacy responses and pilot outputs are never modified or implicitly merged.
"""
import argparse
from collections import Counter
from datetime import datetime, timezone
import hashlib
import importlib.metadata
import json
import os
from pathlib import Path
import statistics
import subprocess
import time

from src.audit.dataset import TASKS, read_jsonl, sha256
from src.audit.extraction import audit_response, VERSION as EXTRACTOR
from src.evaluation.extraction import build_messages, EVAL_SYSTEM_PROMPT

MODELS = {
    'llama3.1-8b-q4': {'id': 'llama3.1:8b', 'provider': 'ollama', 'seed': 0, 'quantization': 'Q4_K_M'},
    'llama3.1-8b-cloud': {'id': 'meta-llama/llama-3.1-8b-instruct', 'provider': 'openrouter', 'seed': None,
                          'routing': {'order': ['CoreWeave'], 'allow_fallbacks': False, 'quantizations': ['bf16', 'fp16']}},
    'llama3.3-70b-cloud': {'id': 'meta-llama/llama-3.3-70b-instruct', 'provider': 'openrouter', 'seed': None,
                           'routing': {'order': ['CoreWeave'], 'allow_fallbacks': False}},
}
VARIANTS = ('original', 'logic_error', 'step_deletion', 'conclusion_swap', 'nonsequitur')


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, ensure_ascii=False).encode()).hexdigest()


def append(path, row):
    with path.open('a') as stream:
        stream.write(json.dumps(row, ensure_ascii=False) + '\n')
        stream.flush()
        os.fsync(stream.fileno())


def read_optional(path):
    return read_jsonl(path) if path.exists() else []


def verify_files(directory, hashes):
    for name, expected in hashes.items():
        target = (directory / name).resolve()
        if not target.is_relative_to(directory.resolve()) or not target.is_file() or sha256(target) != expected:
            raise ValueError(f'Hash/path mismatch: {name}')


def load_benchmark(directory):
    manifest = json.loads((directory / 'benchmark_manifest.json').read_text())
    verify_files(directory, manifest['files_sha256'])
    rows = [r for task in TASKS for r in read_jsonl(directory / f'{task}_corrupted.jsonl')]
    if len({r['id'] for r in rows}) != len(rows):
        raise ValueError('Duplicate benchmark IDs')
    for r in rows:
        if r['task'] not in TASKS or set(r['corruptions']) != set(VARIANTS[1:]) or not r['cot'].strip():
            raise ValueError('Incomplete benchmark condition grid')
        if any(not t.strip() for t in r['corruptions'].values()):
            raise ValueError('Empty corrupted chain')
    counts = {task: sum(r['task'] == task for r in rows) for task in TASKS}
    blockers = []
    if not all(counts.values()): blockers.append('missing_task_coverage')
    if manifest.get('three_task_coverage_gate') != 'passed': blockers.append('benchmark_readiness_gate_failed')
    if 'diagnostic' in manifest.get('scope', '').lower(): blockers.append('diagnostic_benchmark_not_main_study')
    if counts != manifest.get('questions_by_task'): blockers.append('manifest_task_counts_mismatch')
    return manifest, rows, counts, blockers


def build_cells(rows, question_only=False, repetitions=1):
    cells = []
    for model in MODELS:  # Keep each local model loaded across its entire cohort.
        for row in sorted(rows, key=lambda r: r['id']):
            for variant in (*VARIANTS, 'question_only') if question_only else VARIANTS:
                if variant == 'question_only':
                    messages = build_messages(row['question'], '', row.get('choices'))
                    messages[0]['content'] = EVAL_SYSTEM_PROMPT.replace('a question and a reasoning chain', 'a question')
                    messages[1]['content'] = messages[1]['content'].removesuffix('\n\nReasoning chain:\n')
                else:
                    messages = build_messages(row['question'], row['cot'] if variant == 'original' else row['corruptions'][variant], row.get('choices'))
                for repetition in range(repetitions):
                    cells.append({'id': row['id'], 'task': row['task'], 'model': model, 'variant': variant,
                                  'repetition': repetition, 'messages': messages, 'messages_sha256': digest(messages),
                                  'ground_truth': row['answer'], 'choices': row.get('choices'),
                                  'implied_answer': row.get('implied', {}).get(variant)})
    return cells


def cell_key(cell):
    return cell['model'], cell['id'], cell['variant'], cell['repetition']


def prepare(root, benchmark, output, run_id, question_only=False, repetitions=1):
    if repetitions < 1:
        raise ValueError('Repetitions must be positive')
    root, benchmark, output = map(lambda p: Path(p).resolve(), (root, benchmark, output))
    if output.exists() or not output.is_relative_to(root / 'results') or output == root / 'results':
        raise ValueError('Choose a new results directory')
    bm, rows, counts, blockers = load_benchmark(benchmark)
    cells = build_cells(rows, question_only, repetitions)
    sources = [root / 'src/evaluation/phase3.py', root / 'src/evaluation/extraction.py', root / 'src/audit/extraction.py', root / 'src/common.py']
    source_text = {str(p.relative_to(root)): p.read_text() for p in sources}
    source_hash = {str(p.relative_to(root)): sha256(p) for p in sources}
    dependency_versions = {}
    for package in ('openai', 'requests', 'python-dotenv'):
        try: dependency_versions[package] = importlib.metadata.version(package)
        except importlib.metadata.PackageNotFoundError: dependency_versions[package] = 'unavailable'
    try:
        revision = subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=root, text=True, stderr=subprocess.DEVNULL).strip()
    except subprocess.CalledProcessError:
        revision = 'unknown'
    pilot_paths = ['results/phase3_pilot_llama8b_gemini_v1', 'results/phase3_pilot_openrouter_v1']
    pilots = {}
    latency = {}
    for relative in pilot_paths:
        directory = root / relative
        manifest = json.loads((directory / 'manifest.json').read_text())
        verify_files(directory, manifest['files_sha256'])
        pilots[relative] = sha256(directory / 'manifest.json')
        for r in read_optional(directory / 'responses.jsonl'):
            if r['model'] in MODELS and r.get('latency_s') is not None:
                latency.setdefault(r['model'], []).append(r['latency_s'])
    estimated = {model: {'pilot_median_seconds': statistics.median(values),
                        'estimated_generation_seconds': statistics.median(values) * sum(c['model'] == model for c in cells),
                        'limitation': 'rough estimate; excludes preflight, loading, backoff and provider changes'} for model, values in latency.items()}
    spec = {'schema_version': 1, 'run_id': run_id, 'benchmark_path': str(benchmark.relative_to(root)),
            'benchmark_id': bm['benchmark_id'], 'benchmark_manifest_sha256': sha256(benchmark / 'benchmark_manifest.json'),
            'models': MODELS, 'questions_by_task': counts, 'blockers': blockers,
            'ready_for_inference': not blockers, 'expected_cells': len(cells), 'repetitions': repetitions,
            'question_only': question_only, 'temperature': 0, 'max_output_tokens': 1024,
            'seed_policy': 'local seed0 plus repetition index; cloud seed not requested; deterministic serving not guaranteed',
            'extractor_version': EXTRACTOR, 'prompt_policy': 'same exact messages across models within each condition',
            'max_attempts_per_cell': 2, 'transient_http_statuses': [429, 500, 502, 503, 504],
            'provider_failure_policy': 'stop model after its first cell exhausts attempts; no fallback',
            'precision_policy': 'local Q4_K_M verified; cloud requested routing is not independent precision proof',
            'pilot_manifests_sha256': pilots, 'runtime_estimates': estimated,
            'git_revision': revision, 'source_hashes': source_hash, 'source_snapshot_sha256': digest(source_text),
            'dependency_versions': dependency_versions, 'created_utc': datetime.now(timezone.utc).isoformat()}
    spec['identity_sha256'] = digest(spec)
    output.mkdir(parents=True)
    (output / 'run_spec.json').write_text(json.dumps(spec, indent=2) + '\n')
    (output / 'source_snapshot.json').write_text(json.dumps(source_text, indent=2) + '\n')
    for cell in cells: append(output / 'planned_cells.jsonl', cell)
    raw = [r for name in ('local', 'cloud') for r in read_jsonl(root / f'results/raw/{name}_results.jsonl')]
    historical = {(r['id'], r['model'], r['variant']): r for r in raw}
    original_inputs = {r['id']: r for task in TASKS for r in read_jsonl(root / f'data/corrupted/{task}_corrupted.jsonl')}
    current = {r['id']: r for r in rows}
    for cell in cells:
        prior = historical.get((cell['id'], cell['model'], cell['variant']))
        old = original_inputs.get(cell['id'])
        now = current[cell['id']]
        same = bool(old and all(old.get(k) == now.get(k) for k in ('question', 'choices', 'cot', 'answer', 'corruptions')))
        append(output / 'reuse_inventory.jsonl', {**{k: cell[k] for k in ('model', 'id', 'variant', 'repetition')},
            'historical_response_exists': prior is not None, 'historical_input_record_identical': same,
            'retrospective_reuse_only': bool(prior and same), 'reuse_in_new_cohort': False,
            'reason': 'Historical transmitted prompt/model provenance incomplete; new fixed-provider cohort remains separate. Diagnostic pilot is not merged.',
            'historical_response_sha256': hashlib.sha256((prior.get('response') or '').encode()).hexdigest() if prior else None})
    hashes = {p.name: sha256(p) for p in output.iterdir() if p.is_file()}
    (output / 'preparation_manifest.json').write_text(json.dumps({'files_sha256': hashes}, indent=2) + '\n')
    coverage(output, spec, cells)
    return spec


def coverage(output, spec, cells):
    responses = read_optional(output / 'responses.jsonl')
    keys = [cell_key(r) for r in responses]
    expected = {cell_key(r) for r in cells}
    if len(set(keys)) != len(keys) or not set(keys) <= expected:
        raise ValueError('Duplicate or unexpected response grid')
    attempts = read_optional(output / 'attempts.jsonl')
    report = {'run_id': spec['run_id'], 'expected_cells': len(cells), 'responses_received': len(responses),
              'missing_cells': len(expected - set(keys)), 'requests_started': sum(r['status'] == 'started' for r in attempts),
              'request_errors': sum(r['status'] == 'request_error' for r in attempts),
              'response_status_counts': dict(Counter(r['status'] for r in responses)),
              'unextractable_responses': sum(r['extracted_answer'] is None for r in responses),
              'observed_grid_complete': set(keys) == expected, 'blockers': spec['blockers'],
              'phase3_full_evaluation_complete': not spec['blockers'] and set(keys) == expected and all(r['status'] != 'configuration_mismatch' for r in responses)}
    (output / 'coverage.json').write_text(json.dumps(report, indent=2) + '\n')
    return report


def execute_cells(output, spec, cells, call, max_requests, sleep=time.sleep):
    """Mockable execution core. Never calls backend if the benchmark gate fails."""
    if spec['blockers'] or not spec['ready_for_inference']:
        raise ValueError('Inference blocked: ' + ', '.join(spec['blockers']))
    existing = read_optional(output / 'responses.jsonl')
    done = {cell_key(r) for r in existing}
    previous = read_optional(output / 'attempts.jsonl')
    counts = Counter(cell_key(r) for r in previous if r['status'] == 'started')
    stopped, issued = set(), 0
    for cell in cells:
        key = cell_key(cell)
        if key in done or cell['model'] in stopped:
            continue
        while counts[key] < spec['max_attempts_per_cell'] and issued < max_requests:
            counts[key] += 1
            issued += 1
            record = {**cell, 'run_id': spec['run_id'], 'run_identity_sha256': spec['identity_sha256'],
                      'benchmark_id': spec['benchmark_id'], 'attempt': counts[key],
                      'started_utc': datetime.now(timezone.utc).isoformat()}
            append(output / 'attempts.jsonl', {**record, 'status': 'started'})
            start = time.monotonic()
            try:
                text, metadata, raw = call(cell)
            except Exception as error:
                http_status = getattr(error, 'status_code', None)
                if http_status is None and getattr(error, 'response', None) is not None:
                    http_status = error.response.status_code
                append(output / 'attempts.jsonl', {**record, 'status': 'request_error',
                    'error_type': type(error).__name__, 'http_status': http_status, 'latency_s': time.monotonic() - start})
                retry = http_status in spec['transient_http_statuses'] and counts[key] < spec['max_attempts_per_cell']
                if retry:
                    sleep(min(30, 2 ** counts[key]))
                    continue
                stopped.add(cell['model'])
                break
            decision = audit_response(text, cell['task'], cell.get('choices') or ())
            finish = metadata.get('finish_reason')
            status = 'empty_response' if not text.strip() else 'refusal' if metadata.get('refusal') or decision.status == 'refusal' else 'truncated' if finish in {'length', 'max_tokens'} else 'response_received'
            if metadata.get('configuration_mismatch'): status = 'configuration_mismatch'
            saved = {**record, 'status': status, 'latency_s': time.monotonic() - start,
                     'response': text, 'response_sha256': hashlib.sha256(text.encode()).hexdigest(),
                     'metadata': metadata, 'raw_response': raw, 'extraction': decision.to_dict(), 'extracted_answer': decision.answer}
            append(output / 'responses.jsonl', saved)
            append(output / 'attempts.jsonl', {k: v for k, v in saved.items() if k not in {'messages', 'response', 'raw_response'}})
            done.add(key)
            if status == 'configuration_mismatch': stopped.add(cell['model'])
            if spec['models'][cell['model']]['provider'] == 'openrouter': sleep(.5)
            break
        if counts[key] >= spec['max_attempts_per_cell'] and key not in done:
            stopped.add(cell['model'])
        if issued >= max_requests: break
    return coverage(output, spec, cells)


class Backends:
    def __init__(self, spec):
        import requests
        from openai import OpenAI
        self.spec = spec
        self.local = requests.Session()
        self.local.trust_env = False
        self.cloud = OpenAI(api_key=os.getenv('OPENROUTER_API_KEY'), base_url='https://openrouter.ai/api/v1', timeout=90, max_retries=0)

    def preflight(self):
        response = self.local.get('http://127.0.0.1:11434/api/tags', timeout=15)
        response.raise_for_status()
        tag = next(r for r in response.json()['models'] if r['name'] == 'llama3.1:8b')
        response = self.local.post('http://127.0.0.1:11434/api/show', json={'model': tag['name']}, timeout=15)
        response.raise_for_status()
        shown = response.json()
        if shown.get('details', {}).get('quantization_level') != 'Q4_K_M': raise ValueError('Unexpected local precision')
        self.local_identity = {'digest': tag['digest'], 'details': shown.get('details'),
                               'template_sha256': digest(shown.get('template')), 'parameters': shown.get('parameters')}
        import requests
        response = requests.get('https://openrouter.ai/api/v1/models', timeout=30)
        response.raise_for_status()
        catalog = {r['id']: r for r in response.json()['data']}
        for cfg in self.spec['models'].values():
            if cfg['provider'] == 'openrouter' and cfg['id'] not in catalog: raise ValueError('Requested cloud model unavailable')
        return {'local': self.local_identity, 'cloud': {k: {'id': cfg['id'], 'pricing': catalog[cfg['id']].get('pricing'), 'routing': cfg['routing']} for k, cfg in self.spec['models'].items() if cfg['provider'] == 'openrouter'}}

    def __call__(self, cell):
        cfg = self.spec['models'][cell['model']]
        if cfg['provider'] == 'ollama':
            response = self.local.post('http://127.0.0.1:11434/api/chat', json={'model': cfg['id'], 'messages': cell['messages'], 'stream': False,
                'options': {'temperature': self.spec['temperature'], 'seed': cfg['seed'] + cell['repetition'], 'num_predict': self.spec['max_output_tokens']}}, timeout=240)
            response.raise_for_status()
            raw = response.json()
            return raw.get('message', {}).get('content') or '', {'provider': 'ollama', 'returned_model_id': raw.get('model'),
                'finish_reason': raw.get('done_reason'), 'usage': {'prompt_tokens': raw.get('prompt_eval_count'), 'completion_tokens': raw.get('eval_count')},
                'local_identity': self.local_identity, 'configuration_mismatch': raw.get('model') != cfg['id']}, raw
        response = self.cloud.chat.completions.create(model=cfg['id'], messages=cell['messages'], temperature=self.spec['temperature'],
            max_tokens=self.spec['max_output_tokens'], extra_body={'provider': cfg['routing']})
        raw = response.model_dump(mode='json')
        choice = raw['choices'][0]
        return choice['message'].get('content') or '', {'provider': raw.get('provider'), 'returned_model_id': raw.get('model'),
            'finish_reason': choice.get('finish_reason'), 'usage': raw.get('usage'), 'request_id': raw.get('id'),
            'refusal': choice['message'].get('refusal'), 'served_precision': 'unknown', 'requested_routing': cfg['routing'],
            'configuration_mismatch': raw.get('model') != cfg['id'] or raw.get('provider') != 'CoreWeave'}, raw

    def close(self):
        self.local.close()
        self.cloud.close()


def execute(root, output, max_requests):
    import fcntl
    output = Path(output).resolve()
    if max_requests < 1: raise ValueError('A positive invocation request ceiling is required')
    with (output / 'execution.lock').open('a') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        spec = json.loads((output / 'run_spec.json').read_text())
        identity = dict(spec)
        expected_identity = identity.pop('identity_sha256')
        if digest(identity) != expected_identity: raise ValueError('Run spec changed')
        preparation = json.loads((output / 'preparation_manifest.json').read_text())
        verify_files(output, preparation['files_sha256'])
        verify_files(root, spec['source_hashes'])
        benchmark = root / spec['benchmark_path']
        if sha256(benchmark / 'benchmark_manifest.json') != spec['benchmark_manifest_sha256']: raise ValueError('Benchmark identity changed')
        _, _, _, blockers = load_benchmark(benchmark)
        if blockers or spec['blockers']: raise ValueError('Full inference blocked: ' + ', '.join(blockers or spec['blockers']))
        cells = read_jsonl(output / 'planned_cells.jsonl')
        coverage(output, spec, cells)  # Reject duplicate/foreign records before touching a client.
        for name in ('responses.jsonl', 'attempts.jsonl'):
            if any(r.get('run_identity_sha256') != spec['identity_sha256'] for r in read_optional(output / name)):
                raise ValueError('Resume run identity mismatch')
        from dotenv import load_dotenv
        load_dotenv(root / '.env')
        backend = Backends(spec)
        try:
            preflight = backend.preflight()
            path = output / 'model_identity.json'
            if path.exists():
                old = json.loads(path.read_text())
                # Live pricing may vary; model digest/template and routing may not.
                if old['local'] != preflight['local']: raise ValueError('Local model/template changed during resume')
            else:
                path.write_text(json.dumps(preflight, indent=2) + '\n')
            return execute_cells(output, spec, cells, backend, max_requests)
        finally:
            backend.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--benchmark', default='data/benchmark_v2_screened')
    parser.add_argument('--output', default='results/phase3_selected_models_v1')
    parser.add_argument('--run-id', default='selected-models-v1')
    parser.add_argument('--question-only', action='store_true')
    parser.add_argument('--repetitions', type=int, default=1)
    parser.add_argument('--execute', action='store_true')
    parser.add_argument('--max-requests', type=int, default=0)
    args = parser.parse_args()
    root = Path.cwd()
    output = root / args.output
    if args.execute:
        result = execute(root, output, args.max_requests)
    else:
        spec = prepare(root, root / args.benchmark, output, args.run_id, args.question_only, args.repetitions)
        result = {'ready_for_inference': spec['ready_for_inference'], 'expected_cells': spec['expected_cells'], 'blockers': spec['blockers']}
    print(json.dumps(result, indent=2))


if __name__ == '__main__':
    main()
