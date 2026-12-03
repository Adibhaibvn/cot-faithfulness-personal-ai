"""Complete Flash-Lite with immutable pilot reuse and conservative pacing."""
import argparse
from collections import Counter
from datetime import datetime, timezone
import fcntl
import hashlib
import importlib.metadata
import json
import os
from pathlib import Path
import time

from src.audit.dataset import read_jsonl, sha256
from src.evaluation.flash_lite_pilot import MODEL, normalize, passed
from src.evaluation.gemini_extension import ProviderError
from src.evaluation.gemini_quota_probe import quota_details
from src.evaluation.phase3 import append, cell_key, coverage, digest, execute_cells, load_benchmark, read_optional, verify_files

OUTPUT = 'results/phase3_flash_lite_full_v1'
PILOT = 'results/phase3_flash_lite_pilot_v1'
PARENT = 'results/phase3_repaired_models_v1'


def quota_policy(details):
    text = json.dumps(details)
    daily = 'PerDay' in text or 'per_day' in text
    def delays(v):
        if isinstance(v, dict):
            for k, x in v.items():
                if k == 'retryDelay':
                    try: yield float(str(x).removesuffix('s'))
                    except ValueError: pass
                else: yield from delays(x)
        elif isinstance(v, list):
            for x in v: yield from delays(x)
    delay = max([60, *delays(details)])
    return daily, delay


def validate(root, output):
    spec = json.loads((output / 'run_spec.json').read_text())
    identity = dict(spec); expected = identity.pop('identity_sha256')
    if digest(identity) != expected: raise ValueError('Run specification changed')
    verify_files(root, spec['source_hashes'])
    verify_files(output, json.loads((output / 'preparation_manifest.json').read_text())['files_sha256'])
    pilot = root / PILOT; parent = root / PARENT
    if sha256(pilot / 'manifest.json') != spec['pilot_manifest_sha256']: raise ValueError('Pilot seal changed')
    verify_files(pilot, json.loads((pilot / 'manifest.json').read_text())['files_sha256'])
    if sha256(parent / 'execution_manifest.json') != spec['parent_manifest_sha256']: raise ValueError('Parent seal changed')
    verify_files(parent, json.loads((parent / 'execution_manifest.json').read_text())['files_sha256'])
    bm = root / spec['benchmark_path'] / 'benchmark_manifest.json'
    if sha256(bm) != spec['benchmark_manifest_sha256'] or load_benchmark(bm.parent)[3]: raise ValueError('Benchmark changed')
    for line in (root / 'data/FROZEN_SHA256.txt').read_text().splitlines():
        checksum, path = line.split(maxsplit=1)
        if sha256(root / path) != checksum: raise ValueError('Historical inputs changed')
    return spec


def prepare(root, output):
    if output.exists(): raise ValueError('Output exists; use --execute to resume')
    pilot = root / PILOT; parent = root / PARENT
    verify_files(pilot, json.loads((pilot / 'manifest.json').read_text())['files_sha256'])
    verify_files(parent, json.loads((parent / 'execution_manifest.json').read_text())['files_sha256'])
    old = json.loads((pilot / 'run_spec.json').read_text())
    if load_benchmark(root / old['benchmark_path'])[3]: raise ValueError('Benchmark not ready')
    reused = read_jsonl(pilot / 'responses.jsonl')
    if not passed(reused) or len({cell_key(r) for r in reused}) != 15: raise ValueError('Pilot invalid')
    full = [{**c, 'model': MODEL} for c in read_jsonl(parent / 'planned_cells.jsonl') if c['model'] == 'llama3.1-8b-q4']
    planned = {cell_key(c): c for c in full}
    for r in reused:
        c = planned[cell_key(r)]
        if any(r.get(k) != c.get(k) for k in ('messages', 'ground_truth', 'choices', 'implied_answer')): raise ValueError('Pilot input mismatch')
        if hashlib.sha256(r['response'].encode()).hexdigest() != r['response_sha256']: raise ValueError('Pilot response hash mismatch')
        if r['raw_response'].get('model_version') != MODEL: raise ValueError('Pilot model mismatch')
    reused_keys = {cell_key(r) for r in reused}
    pending = [c for c in full if cell_key(c) not in reused_keys]
    if len(full) != 425 or len(pending) != 410: raise ValueError('Unexpected grid')
    paths = [Path(__file__).resolve(), *[root / p for p in old['source_hashes']]]
    snapshot = {str(p.relative_to(root)): p.read_text() for p in paths}
    spec = {k: old[k] for k in ('benchmark_id', 'benchmark_path', 'benchmark_manifest_sha256', 'models', 'temperature', 'max_output_tokens', 'thinking_policy', 'extractor_version', 'repetitions', 'question_only')}
    spec.update(run_id='flash-lite-repaired85-full-v1', scope='410 new cells plus 15 unchanged pilot records by source reference',
        created_utc=datetime.now(timezone.utc).isoformat(), expected_cells=410, cohort_expected_cells=425, reused_cells=15,
        pilot_manifest_sha256=sha256(pilot / 'manifest.json'), parent_manifest_sha256=sha256(parent / 'execution_manifest.json'),
        minimum_interval_seconds=15, rate_limit_retry_interval_seconds=30, minimum_transient_cooldown_seconds=60,
        maximum_requests=450, max_attempts_per_cell=2, transient_http_statuses=[429, 500, 502, 503, 504], timeout_ms=120000,
        daily_quota_policy='stop immediately on provider daily-quota violation; never reset attempts',
        rate_policy='sequential, at most 4 requests/minute; respect provider RetryInfo; on 429 slow to 2/minute',
        quota_note='500 RPD reported by user, not independently verified; 450 new-request ceiling plus 15 pilot requests leaves 35 of 500 assuming no other usage',
        budget_note=old['budget_note'], blockers=[], ready_for_inference=True,
        source_hashes={str(p.relative_to(root)): sha256(p) for p in paths}, source_snapshot_sha256=digest(snapshot),
        sdk_version=importlib.metadata.version('google-genai'))
    spec['identity_sha256'] = digest(spec)
    output.mkdir()
    (output / 'run_spec.json').write_text(json.dumps(spec, indent=2) + '\n')
    (output / 'source_snapshot.json').write_text(json.dumps(snapshot, indent=2) + '\n')
    for c in full: append(output / 'cohort_planned_cells.jsonl', c)
    for c in pending: append(output / 'planned_cells.jsonl', c)
    for line, r in enumerate(reused, 1):
        append(output / 'reuse_ledger.jsonl', {'model': r['model'], 'id': r['id'], 'variant': r['variant'], 'repetition': r['repetition'],
            'source_file': PILOT + '/responses.jsonl', 'source_line': line, 'source_file_sha256': sha256(pilot / 'responses.jsonl'),
            'source_run_id': r['run_id'], 'source_run_identity_sha256': r['run_identity_sha256'], 'response_sha256': r['response_sha256'],
            'messages_sha256': r['messages_sha256'], 'reason': 'identical input/model/generation/extractor; unchanged pilot response retained once'})
    (output / 'preparation_manifest.json').write_text(json.dumps({'files_sha256': {p.name: sha256(p) for p in output.iterdir()}}, indent=2) + '\n')
    validate(root, output)
    coverage(output, spec, pending)


class Backend:
    def __init__(self, spec, output):
        from dotenv import load_dotenv
        from google import genai
        from google.genai import types
        load_dotenv()
        self.types, self.spec, self.output = types, spec, output
        self.client = genai.Client(api_key=os.getenv('GEMINI_API_KEY') or os.getenv('GOOGLE_API_KEY'),
            http_options=types.HttpOptions(timeout=spec['timeout_ms'], retry_options=types.HttpRetryOptions(attempts=1)))
        self.interval = 30 if any(e['http_status'] == 429 for e in read_optional(output / 'provider_errors.jsonl')) else 15
        self.next_at = time.monotonic() + self.interval

    def __call__(self, cell):
        while self.next_at > time.monotonic(): time.sleep(min(30, self.next_at - time.monotonic()))
        self.next_at = time.monotonic() + self.interval
        try:
            response = self.client.models.generate_content(model=MODEL, contents=cell['messages'][1]['content'],
                config=self.types.GenerateContentConfig(system_instruction=cell['messages'][0]['content'], temperature=self.spec['temperature'], max_output_tokens=self.spec['max_output_tokens']))
        except Exception as error:
            details = quota_details(getattr(error, 'details', {}))
            daily, delay = quota_policy(details)
            code = getattr(error, 'code', None)
            append(self.output / 'provider_errors.jsonl', {'id': cell['id'], 'variant': cell['variant'], 'http_status': code,
                'quota_details': details, 'daily_quota_stop': daily, 'cooldown_seconds': delay})
            if code == 429: self.interval = 30
            self.next_at = time.monotonic() + delay
            wrapped = ProviderError(error)
            if daily: wrapped.status_code = None  # Original HTTP 429 retained above; suppress automatic retry.
            raise wrapped from None
        return normalize(response.model_dump(mode='json'))


def execute(root, output):
    with (output / 'execution.lock').open('a') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        if (output / 'execution_manifest.json').exists(): raise ValueError('Already sealed')
        spec = validate(root, output)
        responses = read_optional(output / 'responses.jsonl'); attempts = read_optional(output / 'attempts.jsonl')
        if any(r['run_identity_sha256'] != spec['identity_sha256'] for r in responses + attempts): raise ValueError('Foreign run record')
        if any(r['status'] == 'configuration_mismatch' for r in responses): raise ValueError('Identity mismatch; no resume')
        if any(e['daily_quota_stop'] for e in read_optional(output / 'provider_errors.jsonl')): raise ValueError('Daily quota stop; new explicit resume policy required')
        remaining = spec['maximum_requests'] - sum(r['status'] == 'started' for r in attempts)
        cells = read_jsonl(output / 'planned_cells.jsonl')
        backend = Backend(spec, output)
        try: execute_cells(output, spec, cells, backend, max(0, remaining))
        finally:
            backend.client.close()
            report = coverage(output, spec, cells)
            (output / 'checkpoint_manifest.json').write_text(json.dumps({'files_sha256': {p.name: sha256(p) for p in output.iterdir() if p.is_file() and p.name not in {'checkpoint_manifest.json', 'execution.lock'}}}, indent=2) + '\n')
            print(json.dumps(report, indent=2), flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__); parser.add_argument('--execute', action='store_true')
    args = parser.parse_args(); root = Path.cwd(); output = root / OUTPUT
    if args.execute: execute(root, output)
    else: prepare(root, output)


if __name__ == '__main__': main()
