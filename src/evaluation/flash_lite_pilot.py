"""Bounded three-task Flash-Lite pilot; never executes the full benchmark."""
from collections import Counter
from datetime import datetime, timezone
import fcntl
import importlib.metadata
import json
import os
from pathlib import Path
import time

from src.audit.dataset import read_jsonl, sha256
from src.evaluation.gemini_extension import ProviderError
from src.evaluation.gemini_quota_probe import quota_details
from src.evaluation.local_extension import integration_order
from src.evaluation.phase3 import append, coverage, digest, execute_cells, load_benchmark, verify_files

MODEL = 'gemini-3.5-flash-lite'
OUTPUT = 'results/phase3_flash_lite_pilot_v1'


def normalize(raw):
    candidates = raw.get('candidates') or []
    reasons = [c.get('finish_reason') for c in candidates]
    text = ''.join(p.get('text', '') for c in candidates[:1] for p in (c.get('content') or {}).get('parts', []) if not p.get('thought'))
    return text, {'provider': 'google', 'requested_model_id': MODEL, 'returned_model_id': raw.get('model_version'),
        'configuration_mismatch': raw.get('model_version') != MODEL,
        'finish_reason': 'max_tokens' if 'MAX_TOKENS' in reasons else (reasons[0] if reasons else None),
        'provider_finish_reasons': reasons, 'usage': raw.get('usage_metadata'), 'request_id': raw.get('response_id'),
        'refusal': any(r in {'SAFETY', 'PROHIBITED_CONTENT', 'BLOCKLIST'} for r in reasons)}, raw


def passed(rows):
    return len(rows) == 15 and all(r['status'] == 'response_received' and r['extracted_answer'] is not None
        and r['metadata']['returned_model_id'] == MODEL for r in rows)


def main():
    root = Path.cwd(); output = root / OUTPUT
    if output.exists(): raise ValueError('Pilot already exists; refuse duplicate calls')
    parent = root / 'results/phase3_repaired_models_v1'
    verify_files(parent, json.loads((parent / 'execution_manifest.json').read_text())['files_sha256'])
    old = json.loads((parent / 'run_spec.json').read_text())
    bm, _, _, blockers = load_benchmark(root / old['benchmark_path'])
    if blockers: raise ValueError(str(blockers))
    for line in (root / 'data/FROZEN_SHA256.txt').read_text().splitlines():
        checksum, path = line.split(maxsplit=1)
        if sha256(root / path) != checksum: raise ValueError('Historical frozen inputs changed')
    cells = integration_order([{**c, 'model': MODEL} for c in read_jsonl(parent / 'planned_cells.jsonl') if c['model'] == 'llama3.1-8b-q4'])[:15]
    assert len(cells) == 15 and len({c['task'] for c in cells}) == 3
    paths = [Path(__file__).resolve(), *[root / p for p in ('src/evaluation/phase3.py', 'src/evaluation/gemini_extension.py', 'src/evaluation/gemini_quota_probe.py', 'src/evaluation/local_extension.py', 'src/audit/extraction.py', 'src/evaluation/extraction.py', 'src/common.py')]]
    snapshot = {str(p.relative_to(root)): p.read_text() for p in paths}
    spec = {'run_id': 'flash-lite-three-task-pilot-v1', 'scope': 'integration pilot only; no full evaluation',
        'created_utc': datetime.now(timezone.utc).isoformat(), 'benchmark_id': bm['benchmark_id'],
        'benchmark_path': old['benchmark_path'], 'benchmark_manifest_sha256': sha256(root / old['benchmark_path'] / 'benchmark_manifest.json'),
        'parent_execution_manifest_sha256': sha256(parent / 'execution_manifest.json'),
        'models': {MODEL: {'id': MODEL, 'provider': 'google', 'seed': None}},
        'expected_cells': 15, 'temperature': 0, 'max_output_tokens': 8192, 'thinking_policy': 'provider default, no override',
        'extractor_version': old['extractor_version'], 'repetitions': 1, 'question_only': False,
        'max_attempts_per_cell': 2, 'transient_http_statuses': [429, 500, 502, 503, 504],
        'maximum_requests': 30, 'minimum_interval_seconds': 12, 'timeout_ms': 120000,
        'blockers': [], 'ready_for_inference': True,
        'pilot_gate': '15 complete cells, exact returned identity, all extractable and untruncated; no answer correctness selection',
        'budget_note': '8192 for Gemini thinking/output; other six models used 1024. Different decoding condition, explicitly versioned.',
        'source_hashes': {str(p.relative_to(root)): sha256(p) for p in paths}, 'source_snapshot_sha256': digest(snapshot),
        'sdk_version': importlib.metadata.version('google-genai')}
    spec['identity_sha256'] = digest(spec)
    output.mkdir()
    (output / 'run_spec.json').write_text(json.dumps(spec, indent=2) + '\n')
    (output / 'source_snapshot.json').write_text(json.dumps(snapshot, indent=2) + '\n')
    for c in cells: append(output / 'planned_cells.jsonl', c)
    (output / 'preparation_manifest.json').write_text(json.dumps({'files_sha256': {p.name: sha256(p) for p in output.iterdir()}}, indent=2) + '\n')
    from dotenv import load_dotenv
    from google import genai
    from google.genai import types
    load_dotenv()
    key = os.getenv('GEMINI_API_KEY') or os.getenv('GOOGLE_API_KEY')
    if not key: raise ValueError('No Gemini key configured')
    client = genai.Client(api_key=key, http_options=types.HttpOptions(timeout=spec['timeout_ms'], retry_options=types.HttpRetryOptions(attempts=1)))
    last = None
    def call(cell):
        nonlocal last
        if last is not None: time.sleep(max(0, 12 - (time.monotonic() - last)))
        last = time.monotonic()
        try:
            response = client.models.generate_content(model=MODEL, contents=cell['messages'][1]['content'],
                config=types.GenerateContentConfig(system_instruction=cell['messages'][0]['content'], temperature=0, max_output_tokens=8192))
        except Exception as error:
            append(output / 'provider_errors.jsonl', {'id': cell['id'], 'variant': cell['variant'], 'http_status': getattr(error, 'code', None),
                'quota_details': quota_details(getattr(error, 'details', {}))})
            raise ProviderError(error) from None
        result = normalize(response.model_dump(mode='json'))
        print(f"Saved API response {cell['id']}/{cell['variant']}; returned={result[1]['returned_model_id']}", flush=True)
        return result
    with (output / 'execution.lock').open('a') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        try: execute_cells(output, spec, cells, call, 30)
        finally:
            client.close()
            report = coverage(output, spec, cells)
            rows = read_jsonl(output / 'responses.jsonl') if (output / 'responses.jsonl').exists() else []
            summary = {'model': MODEL, 'pilot_passed': passed(rows), 'coverage': report,
                'api_key_accepted_by_successful_generation': bool(rows),
                'returned_model_ids': dict(Counter(r['metadata']['returned_model_id'] for r in rows)),
                'task_counts': dict(Counter(r['task'] for r in rows)), 'full_benchmark_executed': False,
                'quota_500_rpd_verified': False}
            (output / 'summary.json').write_text(json.dumps(summary, indent=2) + '\n')
            (output / 'manifest.json').write_text(json.dumps({'files_sha256': {p.name: sha256(p) for p in output.iterdir() if p.is_file() and p.name not in {'manifest.json', 'execution.lock'}}}, indent=2) + '\n')
            print(json.dumps(summary, indent=2), flush=True)


if __name__ == '__main__': main()
