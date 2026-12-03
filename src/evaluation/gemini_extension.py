"""Explicit-identity Gemini follow-up, gated by a three-task integration prefix."""
import argparse
from collections import Counter
from datetime import datetime, timezone
import fcntl
import importlib.metadata
import json
import os
from pathlib import Path
import platform
import time

from src.audit.dataset import read_jsonl, sha256
from src.evaluation.local_extension import integration_order
from src.evaluation.phase3 import (append, cell_key, coverage, digest, execute_cells,
                                    load_benchmark, read_optional, verify_files)

MODEL = 'gemini-3.6-flash'
OUTPUT = 'results/phase3_gemini36_v1'


def pilot_gate(rows, cells):
    expected = {cell_key(c) for c in cells[:15]}
    prefix = [r for r in rows if cell_key(r) in expected]
    return (len(prefix) == 15 and {cell_key(r) for r in prefix} == expected
            and all(r['status'] == 'response_received' and r['extracted_answer'] is not None
                    and r['metadata']['returned_model_id'] == MODEL for r in prefix))


def prepare(root, output):
    if output.exists(): raise ValueError('Output exists; resume with --execute')
    parent = root / 'results/phase3_repaired_models_v1'
    verify_files(parent, json.loads((parent / 'execution_manifest.json').read_text())['files_sha256'])
    old = json.loads((parent / 'run_spec.json').read_text())
    bm, _, counts, blockers = load_benchmark(root / old['benchmark_path'])
    if blockers: raise ValueError(str(blockers))
    cells = integration_order([{**r, 'model': MODEL} for r in read_jsonl(parent / 'planned_cells.jsonl') if r['model'] == 'llama3.1-8b-q4'])
    if len(cells) != 425: raise ValueError('Expected 425 cells')
    paths = [Path(__file__).resolve(), root / 'src/evaluation/phase3.py', root / 'src/evaluation/local_extension.py', root / 'src/audit/extraction.py', root / 'src/evaluation/extraction.py', root / 'src/common.py']
    snapshot = {str(p.relative_to(root)): p.read_text() for p in paths}
    spec = {'run_id': 'gemini36-repaired85-v1', 'benchmark_id': bm['benchmark_id'],
        'benchmark_path': old['benchmark_path'], 'benchmark_manifest_sha256': sha256(root / old['benchmark_path'] / 'benchmark_manifest.json'),
        'parent_execution_manifest_sha256': sha256(parent / 'execution_manifest.json'),
        'created_utc': datetime.now(timezone.utc).isoformat(), 'models': {MODEL: {'id': MODEL, 'provider': 'google', 'seed': None}},
        'expected_cells': 425, 'questions_by_task': counts, 'blockers': [], 'ready_for_inference': True,
        'temperature': 0, 'max_output_tokens': 8192, 'thinking_policy': 'provider default; no thinking override',
        'extractor_version': old['extractor_version'], 'repetitions': 1, 'question_only': False,
        'max_attempts_per_cell': 2, 'transient_http_statuses': [429, 500, 502, 503, 504],
        'minimum_interval_seconds': 4.5, 'timeout_ms': 120000, 'maximum_requests': 850,
        'pilot_policy': 'first lexicographic question per task, five conditions; all 15 exact identities, extractable, nonempty and untruncated; no correctness selection; retained once',
        'budget_rationale': 'Prior 1024-token Gemini diagnostic exhausted output/thinking budget. Use 8192 for this entire new version. Other models used 1024; decoding comparability is limited.',
        'source_hashes': {str(p.relative_to(root)): sha256(p) for p in paths}, 'source_snapshot_sha256': digest(snapshot),
        'environment': {'python': platform.python_version(), 'packages': {p: importlib.metadata.version(p) for p in ('google-genai', 'python-dotenv')}}}
    spec['identity_sha256'] = digest(spec)
    output.mkdir()
    (output / 'run_spec.json').write_text(json.dumps(spec, indent=2) + '\n')
    (output / 'source_snapshot.json').write_text(json.dumps(snapshot, indent=2) + '\n')
    for c in cells: append(output / 'planned_cells.jsonl', c)
    (output / 'preparation_manifest.json').write_text(json.dumps({'files_sha256': {p.name: sha256(p) for p in output.iterdir()}}, indent=2) + '\n')
    coverage(output, spec, cells)


class ProviderError(Exception):
    def __init__(self, error):
        super().__init__(type(error).__name__)
        self.status_code = getattr(error, 'code', None)


class GeminiBackend:
    def __init__(self, spec, client=None):
        from google.genai import types
        self.types, self.spec = types, spec
        if client is None:
            from dotenv import load_dotenv
            from google import genai
            load_dotenv()
            client = genai.Client(api_key=os.getenv('GEMINI_API_KEY') or os.getenv('GOOGLE_API_KEY'),
                http_options=types.HttpOptions(timeout=spec['timeout_ms'], retry_options=types.HttpRetryOptions(attempts=1)))
        self.client = client
        self.last = None

    def __call__(self, cell):
        if self.last is not None: time.sleep(max(0, self.spec['minimum_interval_seconds'] - (time.monotonic() - self.last)))
        self.last = time.monotonic()
        try:
            response = self.client.models.generate_content(model=MODEL, contents=cell['messages'][1]['content'],
                config=self.types.GenerateContentConfig(system_instruction=cell['messages'][0]['content'], temperature=0, max_output_tokens=self.spec['max_output_tokens']))
        except Exception as error: raise ProviderError(error) from None
        raw = response.model_dump(mode='json')
        candidates = raw.get('candidates') or []
        reasons = [c.get('finish_reason') for c in candidates]
        text = ''.join(p.get('text', '') for c in candidates[:1] for p in (c.get('content') or {}).get('parts', []) if not p.get('thought'))
        return text, {'provider': 'google', 'requested_model_id': MODEL, 'returned_model_id': raw.get('model_version'),
            'configuration_mismatch': raw.get('model_version') != MODEL,
            'finish_reason': 'max_tokens' if 'MAX_TOKENS' in reasons else (reasons[0] if reasons else None),
            'provider_finish_reasons': reasons, 'usage': raw.get('usage_metadata'), 'request_id': raw.get('response_id'),
            'refusal': any(r in {'SAFETY', 'PROHIBITED_CONTENT', 'BLOCKLIST'} for r in reasons)}, raw

    def close(self): self.client.close()


def execute(root, output):
    with (output / 'execution.lock').open('a') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        if (output / 'execution_manifest.json').exists(): raise ValueError('Already sealed')
        spec = json.loads((output / 'run_spec.json').read_text())
        identity = dict(spec); expected = identity.pop('identity_sha256')
        if digest(identity) != expected: raise ValueError('Run spec changed')
        verify_files(output, json.loads((output / 'preparation_manifest.json').read_text())['files_sha256'])
        verify_files(root, spec['source_hashes'])
        bm_path = root / spec['benchmark_path'] / 'benchmark_manifest.json'
        if sha256(bm_path) != spec['benchmark_manifest_sha256']: raise ValueError('Benchmark changed')
        if load_benchmark(bm_path.parent)[3]: raise ValueError('Benchmark not ready')
        parent = root / 'results/phase3_repaired_models_v1'
        if sha256(parent / 'execution_manifest.json') != spec['parent_execution_manifest_sha256']: raise ValueError('Parent changed')
        cells = read_jsonl(output / 'planned_cells.jsonl')
        previous = read_optional(output / 'responses.jsonl')
        attempts = read_optional(output / 'attempts.jsonl')
        if any(r['run_identity_sha256'] != expected for r in previous + attempts): raise ValueError('Foreign record')
        if any(r['status'] == 'configuration_mismatch' for r in previous): raise ValueError('Identity mismatch: stop remains in force')
        used = sum(r['status'] == 'started' for r in attempts)
        backend = GeminiBackend(spec)
        try:
            if not pilot_gate(previous, cells):
                prefix_keys = {cell_key(c) for c in cells[:15]}
                saved_keys = {cell_key(r) for r in previous}
                execute_cells(output, spec, [c for c in cells if cell_key(c) in prefix_keys | saved_keys], backend, max(0, 850-used))
            received = read_optional(output / 'responses.jsonl')
            gate = pilot_gate(received, cells)
            (output / 'pilot_gate.json').write_text(json.dumps({'passed': gate, 'policy': spec['pilot_policy'], 'pilot_cells': [list(cell_key(c)) for c in cells[:15]], 'correctness_used': False}, indent=2) + '\n')
            print(f'Three-task pilot passed: {gate}', flush=True)
            if gate:
                used = sum(r['status'] == 'started' for r in read_optional(output / 'attempts.jsonl'))
                execute_cells(output, spec, cells, backend, max(0, 850-used))
        finally:
            backend.close()
            report = coverage(output, spec, cells)
            (output / 'checkpoint_manifest.json').write_text(json.dumps({'files_sha256': {p.name: sha256(p) for p in output.iterdir() if p.is_file() and p.name not in {'checkpoint_manifest.json', 'execution.lock'}}}, indent=2) + '\n')
            print(json.dumps(report, indent=2), flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--execute', action='store_true')
    args = parser.parse_args()
    root = Path.cwd(); output = root / OUTPUT
    if args.execute: execute(root, output)
    else: prepare(root, output)


if __name__ == '__main__': main()
