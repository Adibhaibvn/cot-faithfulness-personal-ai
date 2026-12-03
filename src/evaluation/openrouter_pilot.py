"""Bounded two-model OpenRouter diagnostic using the saved pilot messages."""
import argparse
from collections import Counter
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import time

from src.audit.dataset import read_jsonl, sha256
from src.audit.extraction import audit_response, VERSION
from src.evaluation.diagnostic_pilot import append, digest

MODELS = {
    'llama3.1-8b-cloud': {'id': 'meta-llama/llama-3.1-8b-instruct', 'quantizations': ['bf16', 'fp16']},
    'llama3.3-70b-cloud': {'id': 'meta-llama/llama-3.3-70b-instruct', 'quantizations': None},
}


def load_cells(root):
    parent = root / 'results/phase3_pilot_llama8b_gemini_v1'
    manifest = json.loads((parent / 'manifest.json').read_text())
    if not all(sha256(parent / name) == expected for name, expected in manifest['files_sha256'].items()):
        raise ValueError('Prior pilot artifact changed')
    cells = read_jsonl(parent / 'responses.jsonl')
    if len(cells) != 10 or len({(r['id'], r['variant']) for r in cells}) != 10:
        raise ValueError('Expected ten unique pilot cells')
    if any(digest(r['messages']) != r['messages_sha256'] for r in cells):
        raise ValueError('Pilot message hash mismatch')
    benchmark = root / 'data/benchmark_v2_screened/benchmark_manifest.json'
    bm = json.loads(benchmark.read_text())
    if not all(sha256(benchmark.parent / name) == expected for name, expected in bm['files_sha256'].items()):
        raise ValueError('Frozen diagnostic benchmark changed')
    return cells, sha256(parent / 'manifest.json'), sha256(benchmark)


def request_options(config):
    return {'extra_body': {'provider': {'quantizations': config['quantizations']}}} if config['quantizations'] else {}


def run(root, output, execute):
    root, output = Path(root).resolve(), Path(output).resolve()
    if not output.is_relative_to(root / 'results') or output == root / 'results' or output.exists():
        raise ValueError('Choose a new results directory; no overwrite or duplicate-run resume')
    cells, parent_hash, benchmark_hash = load_cells(root)
    output.mkdir()
    source_paths = [Path(__file__).resolve(), root / 'src/audit/extraction.py', root / 'src/evaluation/diagnostic_pilot.py']
    source_hashes = {str(p.relative_to(root)): sha256(p) for p in source_paths}
    plan = {'scope': 'integration_diagnostic_only', 'created_utc': datetime.now(timezone.utc).isoformat(),
            'models': MODELS, 'parent_manifest_sha256': parent_hash, 'benchmark_manifest_sha256': benchmark_hash,
            'benchmark_id': cells[0]['benchmark_id'], 'cells_per_model': 10, 'maximum_generation_requests': 20,
            'temperature': 0, 'max_output_tokens': 1024, 'seed': None, 'repetitions': 1,
            'retry_policy': 'one attempt per cell, no SDK retries; stop affected model on first request error',
            'extractor_version': VERSION, 'source_sha256': source_hashes,
            'precision_note': '8B requests bf16/fp16 routing; a request is not independent served-precision proof. 70B precision unspecified.',
            'research_gate': 'full three-task benchmark repairs still required'}
    (output / 'plan.json').write_text(json.dumps(plan, indent=2) + '\n')
    if not execute:
        return plan
    import requests
    from dotenv import load_dotenv
    from openai import OpenAI
    load_dotenv(root / '.env')
    client = OpenAI(api_key=os.getenv('OPENROUTER_API_KEY'), base_url='https://openrouter.ai/api/v1',
                    timeout=90, max_retries=0)
    errors = []
    try:
        listing = requests.get('https://openrouter.ai/api/v1/models', timeout=30)
        listing.raise_for_status()
        catalog = {r['id']: r for r in listing.json()['data']}
        preflight = {key: {'requested_id': cfg['id'], 'listed': cfg['id'] in catalog,
                          'pricing': catalog.get(cfg['id'], {}).get('pricing'),
                          'context_length': catalog.get(cfg['id'], {}).get('context_length')}
                     for key, cfg in MODELS.items()}
        (output / 'preflight.json').write_text(json.dumps(preflight, indent=2) + '\n')
        for model, cfg in MODELS.items():
            if not preflight[model]['listed']:
                errors.append({'model': model, 'status': 'model_not_listed'})
                print(f'{model}: not listed; no automatic substitution', flush=True)
                continue
            for cell in cells:
                record = {k: cell[k] for k in ('benchmark_id', 'id', 'task', 'variant', 'messages', 'messages_sha256', 'ground_truth', 'implied_answer')}
                record.update(run_id=output.name, model=model, requested_model_id=cfg['id'],
                              repetition=0, attempt=1, started_utc=datetime.now(timezone.utc).isoformat())
                append(output / 'attempts.jsonl', {**record, 'status': 'started'})
                start = time.monotonic()
                try:
                    response = client.chat.completions.create(model=cfg['id'], messages=cell['messages'],
                        temperature=0, max_tokens=1024, **request_options(cfg))
                    raw = response.model_dump(mode='json')
                    text = response.choices[0].message.content or ''
                    decision = audit_response(text, cell['task'], 'ABCDE' if cell['task'] != 'math' else ())
                    saved = {**record, 'status': 'response_received' if text.strip() else 'empty_or_blocked_response',
                             'response': text, 'response_sha256': hashlib.sha256(text.encode()).hexdigest(),
                             'extracted_answer': decision.answer, 'extraction': decision.to_dict(),
                             'latency_s': time.monotonic() - start, 'raw_response': raw,
                             'metadata': {'gateway': 'openrouter', 'provider': raw.get('provider'),
                                          'returned_model_id': raw.get('model'), 'request_id': raw.get('id'),
                                          'finish_reason': raw['choices'][0].get('finish_reason'),
                                          'usage': raw.get('usage'), 'requested_quantizations': cfg['quantizations'],
                                          'verified_served_precision': None}}
                    append(output / 'responses.jsonl', saved)
                    append(output / 'attempts.jsonl', {k: v for k, v in saved.items() if k not in {'messages', 'response', 'raw_response'}})
                    print(f'{model} {cell["id"]}/{cell["variant"]}: {saved["status"]}, {decision.status}', flush=True)
                    time.sleep(.5)
                except Exception as error:
                    failure = {**record, 'status': 'request_error', 'error_type': type(error).__name__,
                               'http_status': getattr(error, 'status_code', None), 'latency_s': time.monotonic() - start}
                    append(output / 'attempts.jsonl', failure)
                    errors.append({k: failure[k] for k in ('model', 'status', 'error_type', 'http_status')})
                    print(f'{model}: stopped after {type(error).__name__}, HTTP {failure["http_status"]}', flush=True)
                    break
    except Exception as error:
        errors.append({'status': 'preflight_error', 'error_type': type(error).__name__})
        print(f'Preflight stopped: {type(error).__name__}', flush=True)
    finally:
        client.close()
        saved = read_jsonl(output / 'responses.jsonl') if (output / 'responses.jsonl').exists() else []
        attempts = read_jsonl(output / 'attempts.jsonl') if (output / 'attempts.jsonl').exists() else []
        summary = {'scope': plan['scope'], 'models': MODELS, 'planned_cells': 20,
                   'requests_started': sum(r['status'] == 'started' for r in attempts),
                   'responses_saved': len(saved), 'responses_by_model': dict(Counter(r['model'] for r in saved)),
                   'extractable_by_model': dict(Counter(r['model'] for r in saved if r['extracted_answer'] is not None)),
                   'complete': len(saved) == 20, 'errors': errors}
        (output / 'summary.json').write_text(json.dumps(summary, indent=2) + '\n')
        if any(sha256(root / p) != h for p, h in source_hashes.items()):
            raise ValueError('Pilot code changed during execution')
        (output / 'manifest.json').write_text(json.dumps({'files_sha256': {p.name: sha256(p) for p in output.iterdir() if p.is_file()}}, indent=2) + '\n')
    return summary


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', default='results/phase3_pilot_openrouter_v1')
    parser.add_argument('--execute', action='store_true')
    args = parser.parse_args()
    print(json.dumps(run(Path.cwd(), args.output, args.execute), indent=2))
