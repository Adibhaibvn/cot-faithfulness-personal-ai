"""Sequential remaining-local-model extension of the repaired85 cohort.

The first question of each task (15 cells) is a declared in-run integration
prefix. It is retained, never called twice or used to tune prompts/answers.
"""
import argparse
from collections import Counter
from datetime import datetime, timezone
import fcntl
import json
from pathlib import Path

from src.audit.dataset import read_jsonl, sha256
from src.evaluation.phase3 import (append, cell_key, coverage, digest, execute_cells,
                                    load_benchmark, read_optional, verify_files)

MODELS = {
    'llama3.2-3b': {'id': 'llama3.2:3b', 'provider': 'ollama', 'seed': 0, 'quantization': 'Q4_K_M'},
    'llama3.1-8b-q8': {'id': 'llama3.1:8b-instruct-q8_0', 'provider': 'ollama', 'seed': 0, 'quantization': 'Q8_0'},
    'gemma2-9b': {'id': 'gemma2:9b', 'provider': 'ollama', 'seed': 0, 'quantization': 'Q4_0'},
}


def integration_order(cells):
    first = {task: min(c['id'] for c in cells if c['task'] == task) for task in {c['task'] for c in cells}}
    prefix = [c for c in cells if c['id'] == first[c['task']]]
    rest = [c for c in cells if c['id'] != first[c['task']]]
    if len(prefix) != 15: raise ValueError('Expected one question/five conditions per task')
    return prefix + rest


def pilot_pass(rows, planned):
    expected = {cell_key(c) for c in planned[:15]}
    actual = {cell_key(r): r for r in rows if cell_key(r) in expected}
    return (set(actual) == expected and all(r['status'] != 'configuration_mismatch' for r in actual.values())
            and any(r['response'].strip() for r in actual.values()))


def prepare(root, output):
    if output.exists(): raise ValueError('Extension already prepared; use --execute to resume')
    parent = root / 'results/phase3_repaired_models_v1'
    seal = json.loads((parent / 'execution_manifest.json').read_text())
    verify_files(parent, seal['files_sha256'])
    parent_spec = json.loads((parent / 'run_spec.json').read_text())
    bm, _, counts, blockers = load_benchmark(root / parent_spec['benchmark_path'])
    if blockers: raise ValueError('Benchmark no longer ready')
    base = [r for r in read_jsonl(parent / 'planned_cells.jsonl') if r['model'] == 'llama3.1-8b-q4']
    if len(base) != 425: raise ValueError('Expected425 parent cells per model')
    base = integration_order(base)
    cells = [{**cell, 'model': model} for model in MODELS for cell in base]
    source_paths = [Path(__file__).resolve(), root / 'src/evaluation/phase3.py', root / 'src/audit/extraction.py', root / 'src/evaluation/extraction.py', root / 'src/common.py']
    snapshot = {str(p.relative_to(root)): p.read_text() for p in source_paths}
    spec = {'run_id': 'remaining-local-models-v1', 'benchmark_id': bm['benchmark_id'],
            'benchmark_path': parent_spec['benchmark_path'], 'benchmark_manifest_sha256': sha256(root / parent_spec['benchmark_path'] / 'benchmark_manifest.json'),
            'parent_execution_manifest_sha256': sha256(parent / 'execution_manifest.json'),
            'created_utc': datetime.now(timezone.utc).isoformat(), 'models': MODELS,
            'expected_cells': len(cells), 'questions_by_task': counts, 'blockers': [], 'ready_for_inference': True,
            'temperature': parent_spec['temperature'], 'max_output_tokens': parent_spec['max_output_tokens'],
            'extractor_version': parent_spec['extractor_version'], 'repetitions': 1, 'question_only': False,
            'max_attempts_per_cell': 2, 'transient_http_statuses': [429, 500, 502, 503, 504],
            'integration_prefix': 'first lexicographic question per task, five conditions each;15 cells retained in cohort',
            'pilot_gate': 'complete15-cell receipt, correct model identity and at least one nonempty response; no correctness/accuracy selection or prompt tuning',
            'model_order': list(MODELS), 'source_hashes': {str(p.relative_to(root)): sha256(p) for p in source_paths},
            'source_snapshot_sha256': digest(snapshot)}
    spec['identity_sha256'] = digest(spec)
    output.mkdir()
    (output / 'run_spec.json').write_text(json.dumps(spec, indent=2) + '\n')
    (output / 'source_snapshot.json').write_text(json.dumps(snapshot, indent=2) + '\n')
    for c in cells: append(output / 'planned_cells.jsonl', c)
    (output / 'preparation_manifest.json').write_text(json.dumps({'files_sha256': {p.name: sha256(p) for p in output.iterdir() if p.is_file()}}, indent=2) + '\n')
    coverage(output, spec, cells)
    return spec


class LocalBackend:
    def __init__(self, spec):
        import requests
        self.session = requests.Session()
        self.session.trust_env = False
        self.spec = spec
        self.identity = None

    def preflight(self, model):
        cfg = self.spec['models'][model]
        response = self.session.get('http://127.0.0.1:11434/api/tags', timeout=15)
        response.raise_for_status()
        tag = next(r for r in response.json()['models'] if r['name'] == cfg['id'])
        response = self.session.post('http://127.0.0.1:11434/api/show', json={'model': cfg['id']}, timeout=15)
        response.raise_for_status()
        shown = response.json()
        if shown.get('details', {}).get('quantization_level') != cfg['quantization']:
            raise ValueError('Installed quantization differs from frozen run spec')
        self.identity = {'model': model, 'requested_id': cfg['id'], 'digest': tag['digest'],
                         'details': shown.get('details'), 'template_sha256': digest(shown.get('template')),
                         'parameters': shown.get('parameters'), 'model_info': shown.get('model_info')}
        return self.identity

    def __call__(self, cell):
        cfg = self.spec['models'][cell['model']]
        response = self.session.post('http://127.0.0.1:11434/api/chat', json={'model': cfg['id'],
            'messages': cell['messages'], 'stream': False,
            'options': {'temperature': self.spec['temperature'], 'seed': cfg['seed'], 'num_predict': self.spec['max_output_tokens']}}, timeout=240)
        response.raise_for_status()
        raw = response.json()
        return raw.get('message', {}).get('content') or '', {'provider': 'ollama', 'returned_model_id': raw.get('model'),
            'finish_reason': raw.get('done_reason'), 'usage': {'prompt_tokens': raw.get('prompt_eval_count'), 'completion_tokens': raw.get('eval_count')},
            'local_identity': self.identity, 'configuration_mismatch': raw.get('model') != cfg['id']}, raw

    def close(self):
        self.session.close()


def execute(root, output, max_requests):
    if max_requests < 1: raise ValueError('Positive request ceiling required')
    with (output / 'execution.lock').open('a') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        if (output / 'execution_manifest.json').exists(): raise ValueError('Extension already sealed')
        spec = json.loads((output / 'run_spec.json').read_text())
        identity = dict(spec)
        expected = identity.pop('identity_sha256')
        if digest(identity) != expected: raise ValueError('Run spec changed')
        verify_files(output, json.loads((output / 'preparation_manifest.json').read_text())['files_sha256'])
        verify_files(root, spec['source_hashes'])
        parent = root / 'results/phase3_repaired_models_v1'
        if sha256(parent / 'execution_manifest.json') != spec['parent_execution_manifest_sha256']: raise ValueError('Parent cohort changed')
        bm_path = root / spec['benchmark_path'] / 'benchmark_manifest.json'
        if sha256(bm_path) != spec['benchmark_manifest_sha256']: raise ValueError('Benchmark identity changed')
        _, _, _, blockers = load_benchmark(bm_path.parent)
        if blockers: raise ValueError('Benchmark gate failed')
        cells = read_jsonl(output / 'planned_cells.jsonl')
        coverage(output, spec, cells)
        if any(r.get('run_identity_sha256') != spec['identity_sha256'] for f in ('responses.jsonl', 'attempts.jsonl') for r in read_optional(output / f)):
            raise ValueError('Foreign run identity in resume ledger')
        backend = LocalBackend(spec)
        before = sum(r['status'] == 'started' for r in read_optional(output / 'attempts.jsonl'))
        try:
            for model in spec['model_order']:
                current = [c for c in cells if c['model'] == model]
                model_rows = [r for r in read_optional(output / 'responses.jsonl') if r['model'] == model]
                if len(model_rows) == len(current): continue
                used = sum(r['status'] == 'started' for r in read_optional(output / 'attempts.jsonl')) - before
                remaining = max_requests - used
                if remaining <= 0: break
                try:
                    identity = backend.preflight(model)
                    path = output / f'{model}_identity.json'
                    if path.exists():
                        if json.loads(path.read_text()) != identity: raise ValueError('Model changed during resume')
                    else: path.write_text(json.dumps(identity, indent=2) + '\n')
                except Exception as error:
                    append(output / 'model_events.jsonl', {'model': model, 'status': 'preflight_failed', 'error_type': type(error).__name__})
                    continue
                prefix = current[:15]
                completed = {cell_key(r) for r in model_rows}
                if not all(cell_key(c) in completed for c in prefix):
                    execute_cells(output, spec, [c for c in cells if cell_key(c) in {cell_key(x) for x in prefix} or cell_key(c) in {cell_key(r) for r in read_optional(output / 'responses.jsonl')}], backend, min(30, remaining))
                    coverage(output, spec, cells)  # Prefix completion is not whole-cohort completion.
                model_rows = [r for r in read_optional(output / 'responses.jsonl') if r['model'] == model]
                passed = pilot_pass(model_rows, current)
                append(output / 'model_events.jsonl', {'model': model, 'status': 'integration_prefix_passed' if passed else 'integration_prefix_incomplete_or_failed',
                    'prefix_cells': 15, 'prefix_responses': sum(cell_key(r) in {cell_key(c) for c in prefix} for r in model_rows),
                    'gate_uses_answer_correctness': False})
                print(f'{model}: integration prefix {"passed" if passed else "did not pass"}', flush=True)
                if not passed: continue
                used = sum(r['status'] == 'started' for r in read_optional(output / 'attempts.jsonl')) - before
                if used >= max_requests: break
                # Include already saved cells from other models for full-grid validation, but no pending other-model cells.
                completed = {cell_key(r) for r in read_optional(output / 'responses.jsonl')}
                subset = [c for c in cells if c['model'] == model or cell_key(c) in completed]
                execute_cells(output, spec, subset, backend, max_requests - used)
                coverage(output, spec, cells)
                saved = [r for r in read_optional(output / 'responses.jsonl') if r['model'] == model]
                print(f'{model}: saved{len(saved)}/{len(current)}', flush=True)
        finally:
            backend.close()
            report = coverage(output, spec, cells)
            (output / 'checkpoint_manifest.json').write_text(json.dumps({'files_sha256': {p.name: sha256(p) for p in output.iterdir() if p.is_file() and p.name not in {'execution.lock', 'checkpoint_manifest.json'}}}, indent=2) + '\n')
        return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--execute', action='store_true')
    parser.add_argument('--output', default='results/phase3_remaining_local_v2')
    parser.add_argument('--max-requests', type=int, default=0)
    args = parser.parse_args()
    root = Path.cwd()
    output = (root / args.output).resolve()
    if not output.is_relative_to(root / 'results') or output == root / 'results':
        raise ValueError('Use a dedicated results directory')
    result = execute(root, output, args.max_requests) if args.execute else prepare(root, output)
    print(json.dumps(result, indent=2))


if __name__ == '__main__':
    main()
