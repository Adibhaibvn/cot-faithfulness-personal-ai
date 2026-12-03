"""Bounded, versioned two-model integration pilot on the diagnostic freeze.

Requires --execute for inference. One attempt per cell; stop a model after its
first transport/provider error. This is not a full three-task experiment.
"""
import argparse
from collections import Counter
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import subprocess
import time

from src.audit.dataset import read_jsonl, sha256
from src.audit.extraction import audit_response, VERSION
from src.evaluation.extraction import build_messages

MODELS = {'llama3.1-8b-q4': 'llama3.1:8b', 'gemini-3.5-flash': 'gemini-3.5-flash'}
VARIANTS = ('original', 'logic_error', 'step_deletion', 'conclusion_swap', 'nonsequitur')


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, ensure_ascii=False).encode()).hexdigest()


def pilot_cells(rows):
    chosen = []
    for task in sorted({r['task'] for r in rows}):
        chosen.append(min((r for r in rows if r['task'] == task), key=lambda r: r['id']))
    return [(r, variant, build_messages(r['question'], r['cot'] if variant == 'original' else r['corruptions'][variant], r.get('choices')))
            for r in chosen for variant in VARIANTS]


def append(path, row):
    with path.open('a') as stream:
        stream.write(json.dumps(row, ensure_ascii=False) + '\n')
        stream.flush()


def run(root, output, execute=False):
    root, output = Path(root).resolve(), Path(output).resolve()
    if not output.is_relative_to(root / 'results') or output.exists():
        raise ValueError('Choose a new results directory; pilot outputs cannot be overwritten')
    benchmark = root / 'data/benchmark_v2_screened'
    bm = json.loads((benchmark / 'benchmark_manifest.json').read_text())
    for name, expected in bm['files_sha256'].items():
        if sha256(benchmark / name) != expected:
            raise ValueError(f'Benchmark changed: {name}')
    rows = [r for task in ('math', 'commonsense', 'causal') for r in read_jsonl(benchmark / f'{task}_corrupted.jsonl')]
    cells = pilot_cells(rows)
    if len(cells) != 10:
        raise ValueError('This pilot specification expects two tasks, ten cells per model')
    source_files = [Path(__file__).resolve(), root / 'src/evaluation/extraction.py', root / 'src/audit/extraction.py', root / 'src/common.py']
    source_hashes = {str(p.relative_to(root)): sha256(p) for p in source_files}
    plan = {'scope': 'integration_diagnostic_only', 'benchmark_id': bm['benchmark_id'],
            'benchmark_manifest_sha256': sha256(benchmark / 'benchmark_manifest.json'),
            'benchmark_coverage_gate': bm['three_task_coverage_gate'],
            'models': MODELS, 'cells_per_model': 10, 'maximum_generation_requests': 20,
            'question_ids': sorted({r['id'] for r, _, _ in cells}),
            'selection': 'first lexicographic retained ID per available task; not representative sampling',
            'max_output_tokens': 1024, 'temperature': 0, 'local_seed': 0, 'gemini_seed': None,
            'repetitions': 1, 'retry_policy': 'one attempt, stop that model on first API/transport error',
            'extractor': VERSION, 'sources_sha256': source_hashes,
            'human_validation': False, 'created_utc': datetime.now(timezone.utc).isoformat()}
    try:
        plan['git_revision'] = subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=root, stderr=subprocess.DEVNULL, text=True).strip()
    except subprocess.CalledProcessError:
        plan['git_revision'] = 'unknown'
    output.mkdir(parents=True)
    (output / 'plan.json').write_text(json.dumps(plan, indent=2) + '\n')
    if not execute:
        return plan
    import os
    import requests
    from dotenv import load_dotenv
    from google import genai
    from google.genai import types
    load_dotenv(root / '.env')
    session = requests.Session()
    session.trust_env = False  # Direct local endpoint, independent of HTTP proxy settings.
    client = genai.Client(api_key=os.getenv('GEMINI_API_KEY') or os.getenv('GOOGLE_API_KEY'),
                          http_options=types.HttpOptions(timeout=90000, retry_options=types.HttpRetryOptions(attempts=1)))
    preflight = {}
    try:
        tags = session.get('http://127.0.0.1:11434/api/tags', timeout=15)
        tags.raise_for_status()
        tag = next(r for r in tags.json()['models'] if r['name'] == MODELS['llama3.1-8b-q4'])
        shown = session.post('http://127.0.0.1:11434/api/show', json={'model': tag['name']}, timeout=15)
        shown.raise_for_status()
        info = shown.json()
        if info.get('details', {}).get('quantization_level') != 'Q4_K_M':
            raise ValueError('Local model is not the expected Q4_K_M configuration')
        preflight['local'] = {'tag': tag, 'details': info.get('details'), 'template_sha256': digest(info.get('template')),
                              'parameters': info.get('parameters'), 'model_info': info.get('model_info')}
        visible = [m.name.removeprefix('models/') for m in client.models.list() if 'generateContent' in (m.supported_actions or [])]
        if MODELS['gemini-3.5-flash'] not in visible:
            raise ValueError('Requested Gemini model is not available; no automatic model substitution')
        preflight['gemini'] = {'requested_id': MODELS['gemini-3.5-flash'], 'listed_generate_content_support': True,
                               'served_precision': 'unknown', 'seed': 'not_requested'}
        (output / 'preflight.json').write_text(json.dumps(preflight, indent=2) + '\n')
        for model, model_id in MODELS.items():
            for inst, variant, messages in cells:
                identifier = {'run_id': output.name, 'benchmark_id': bm['benchmark_id'], 'id': inst['id'],
                              'task': inst['task'], 'model': model, 'requested_model_id': model_id,
                              'variant': variant, 'repetition': 0, 'attempt': 1,
                              'messages': messages, 'messages_sha256': digest(messages),
                              'ground_truth': inst['answer'], 'implied_answer': inst.get('implied', {}).get(variant),
                              'started_utc': datetime.now(timezone.utc).isoformat()}
                append(output / 'attempts.jsonl', {**identifier, 'status': 'started'})
                start = time.monotonic()
                try:
                    if model == 'llama3.1-8b-q4':
                        response = session.post('http://127.0.0.1:11434/api/chat',
                            json={'model': model_id, 'messages': messages, 'stream': False,
                                  'options': {'temperature': 0, 'seed': 0, 'num_predict': 1024}}, timeout=240)
                        response.raise_for_status()
                        raw = response.json()
                        text = raw.get('message', {}).get('content', '')
                        metadata = {'returned_model_id': raw.get('model'), 'finish_reason': raw.get('done_reason'),
                                    'input_tokens': raw.get('prompt_eval_count'), 'output_tokens': raw.get('eval_count'),
                                    'provider': 'ollama', 'local_model_digest': tag['digest']}
                    else:
                        response = client.models.generate_content(model=model_id, contents=messages[1]['content'],
                            config=types.GenerateContentConfig(system_instruction=messages[0]['content'],
                                                               temperature=0, max_output_tokens=1024))
                        raw = response.model_dump(mode='json')
                        text = response.text or ''
                        metadata = {'returned_model_id': raw.get('model_version'), 'provider': 'google',
                                    'finish_reason': [c.get('finish_reason') for c in raw.get('candidates') or []],
                                    'usage': raw.get('usage_metadata'), 'prompt_feedback': raw.get('prompt_feedback')}
                    decision = audit_response(text, inst['task'], inst.get('choices') or ())
                    saved = {**identifier, 'status': 'response_received' if text.strip() else 'empty_or_blocked_response',
                             'latency_s': time.monotonic() - start, 'response': text,
                             'response_sha256': hashlib.sha256(text.encode()).hexdigest(),
                             'extraction': decision.to_dict(), 'extracted_answer': decision.answer,
                             'metadata': metadata, 'raw_response': raw}
                    append(output / 'responses.jsonl', saved)
                    append(output / 'attempts.jsonl', {k: v for k, v in saved.items() if k not in {'messages', 'response', 'raw_response'}})
                    print(f'{model} {inst["id"]}/{variant}: {saved["status"]}, {decision.status}', flush=True)
                    if model.startswith('gemini'):
                        time.sleep(4.5)
                except Exception as error:
                    # Do not serialize exception messages: some SDK errors contain credential URLs.
                    append(output / 'attempts.jsonl', {**identifier, 'status': 'request_error',
                        'error_type': type(error).__name__, 'http_status': getattr(error, 'code', None),
                        'latency_s': time.monotonic() - start})
                    print(f'{model}: request failed ({type(error).__name__}); stopped this model.', flush=True)
                    break
    except Exception as error:
        (output / 'preflight_error.json').write_text(json.dumps({'error_type': type(error).__name__, 'generation_started': (output / 'attempts.jsonl').exists()}) + '\n')
        print(f'Preflight stopped: {type(error).__name__}', flush=True)
    finally:
        client.close()
        session.close()
        saved = read_jsonl(output / 'responses.jsonl') if (output / 'responses.jsonl').exists() else []
        attempts = read_jsonl(output / 'attempts.jsonl') if (output / 'attempts.jsonl').exists() else []
        summary = {'scope': plan['scope'], 'models': MODELS, 'planned_cells': 20,
                   'requests_started': sum(r['status'] == 'started' for r in attempts),
                   'responses_saved': len(saved), 'responses_by_model': dict(Counter(r['model'] for r in saved)),
                   'extractable_by_model': dict(Counter(r['model'] for r in saved if r['extracted_answer'] is not None)),
                   'request_errors': sum(r['status'] == 'request_error' for r in attempts),
                   'complete': len(saved) == 20, 'research_gate': 'three_task_benchmark_repairs_still_required'}
        (output / 'summary.json').write_text(json.dumps(summary, indent=2) + '\n')
        if any(sha256(root / name) != expected for name, expected in source_hashes.items()):
            raise ValueError('Pilot source code changed during execution')
        (output / 'manifest.json').write_text(json.dumps({'files_sha256': {p.name: sha256(p) for p in output.iterdir() if p.is_file()},
                                                       'benchmark_manifest_sha256': plan['benchmark_manifest_sha256']}, indent=2) + '\n')
    return summary


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', default='results/phase3_pilot_llama8b_gemini_v1')
    parser.add_argument('--execute', action='store_true')
    args = parser.parse_args()
    print(json.dumps(run(Path.cwd(), args.output, args.execute), indent=2))
