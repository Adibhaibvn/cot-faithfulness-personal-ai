"""One bounded retry of the unanswered math pilot cell; diagnose quota safely."""
import json
import os
from pathlib import Path
from datetime import datetime, timezone
from dotenv import load_dotenv
from google import genai
from google.genai import types
from src.audit.dataset import read_jsonl, sha256


def quota_details(value):
    allowed = {'@type', 'quotaMetric', 'quotaId', 'quotaValue', 'retryDelay', 'reason', 'domain'}
    if isinstance(value, dict):
        return {k: (v if k in allowed else quota_details(v)) for k, v in value.items()
                if k in allowed or isinstance(v, (list, dict))}
    if isinstance(value, list): return [quota_details(v) for v in value if isinstance(v, (list, dict))]
    return None


def main():
    output = Path('results/phase3_gemini36_quota_probe_v1')
    if output.exists(): raise ValueError('Probe already attempted')
    parent = Path('results/phase3_gemini36_v1')
    spec = json.loads((parent / 'run_spec.json').read_text())
    cell = next(c for c in read_jsonl(parent / 'planned_cells.jsonl') if c['id'] == 'math_000' and c['variant'] == 'original')
    assert not any(r['id'] == cell['id'] and r['variant'] == cell['variant'] for r in read_jsonl(parent / 'responses.jsonl'))
    output.mkdir()
    (output / 'plan.json').write_text(json.dumps({'maximum_requests': 1, 'cell': cell, 'parent_spec_sha256': sha256(parent / 'run_spec.json'),
        'model': 'gemini-3.6-flash', 'max_output_tokens': 8192, 'source_sha256': sha256(Path(__file__)),
        'reason': 'Single retry after pilot 429; inspect structured quota metadata; no successful response replacement'}, indent=2))
    load_dotenv()
    client = genai.Client(api_key=os.getenv('GEMINI_API_KEY') or os.getenv('GOOGLE_API_KEY'),
        http_options=types.HttpOptions(timeout=120000, retry_options=types.HttpRetryOptions(attempts=1)))
    try:
        (output / 'started.json').write_text(json.dumps({'started_utc': datetime.now(timezone.utc).isoformat()}))
        response = client.models.generate_content(model='gemini-3.6-flash', contents=cell['messages'][1]['content'],
            config=types.GenerateContentConfig(system_instruction=cell['messages'][0]['content'], temperature=0, max_output_tokens=8192))
        raw = response.model_dump(mode='json')
        (output / 'response.json').write_text(json.dumps(raw, indent=2))
        summary = {'status': 'response_received', 'returned_model_id': raw.get('model_version'), 'scope': 'separate quota diagnostic; not silently merged'}
    except Exception as error:
        summary = {'status': 'request_error', 'http_status': getattr(error, 'code', None), 'error_type': type(error).__name__,
            'quota_details': quota_details(getattr(error, 'details', {}))}
    finally: client.close()
    (output / 'summary.json').write_text(json.dumps(summary, indent=2))
    (output / 'manifest.json').write_text(json.dumps({'files_sha256': {p.name: sha256(p) for p in output.iterdir()}}, indent=2))
    print(json.dumps(summary, indent=2))


if __name__ == '__main__': main()
