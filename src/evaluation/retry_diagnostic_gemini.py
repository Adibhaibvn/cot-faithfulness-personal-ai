"""One bounded Gemini-only continuation of the recorded diagnostic pilot."""
from pathlib import Path
import hashlib
import json
import os
import time
from datetime import datetime, timezone
from src.audit.dataset import read_jsonl, sha256
from src.audit.extraction import audit_response
from src.evaluation.diagnostic_pilot import append
import argparse


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', default='results/phase3_pilot_gemini_continuation_v1')
    args = parser.parse_args()
    root = Path.cwd()
    parent = root / 'results/phase3_pilot_llama8b_gemini_v1'
    output = (root / args.output).resolve()
    if not output.is_relative_to(root / 'results') or output == root / 'results' or output.exists():
        raise ValueError('Continuation already exists; refuse repeated calls')
    manifest = json.loads((parent / 'manifest.json').read_text())
    assert all(sha256(parent / name) == h for name, h in manifest['files_sha256'].items())
    rows = read_jsonl(parent / 'responses.jsonl')
    cells = [r for r in rows if r['model'] == 'llama3.1-8b-q4']
    assert len(cells) == 10 and not any(r['model'].startswith('gemini') for r in rows)
    prior_attempts = []
    prior_manifests = {}
    for folder in [parent, *sorted((root / 'results').glob('phase3_pilot_gemini_continuation_*'))]:
        record = folder / 'manifest.json'
        if not record.exists():
            raise ValueError('Previous attempt ledger is incomplete; inspect before retrying')
        previous = json.loads(record.read_text())
        if not all(sha256(folder / name) == h for name, h in previous['files_sha256'].items()):
            raise ValueError('Previous pilot artifact was modified')
        prior_manifests[str(record.relative_to(root))] = sha256(record)
        if (folder / 'attempts.jsonl').exists():
            prior_attempts.extend(read_jsonl(folder / 'attempts.jsonl'))
    completed = {(r['id'], r['variant']) for r in prior_attempts if r.get('model') == 'gemini-3.5-flash' and r['status'] == 'response_received'}
    cells = [r for r in cells if (r['id'], r['variant']) not in completed]
    if not cells:
        raise ValueError('All Gemini pilot cells already have responses')
    output.mkdir()
    plan = {'scope': 'Gemini-only continuation after initial503', 'model': 'gemini-3.5-flash',
            'parent_manifest_sha256': sha256(parent / 'manifest.json'), 'maximum_requests': len(cells),
            'prior_manifests_sha256': prior_manifests,
            'retry_policy': 'one new attempt per cell; stop on first provider error',
            'source_sha256': sha256(Path(__file__)), 'temperature': 0, 'max_output_tokens': 1024,
            'seed': None, 'repetition': 0}
    (output / 'plan.json').write_text(json.dumps(plan, indent=2) + '\n')
    from dotenv import load_dotenv
    from google import genai
    from google.genai import types
    load_dotenv()
    client = genai.Client(api_key=os.getenv('GEMINI_API_KEY') or os.getenv('GOOGLE_API_KEY'),
                          http_options=types.HttpOptions(timeout=90000, retry_options=types.HttpRetryOptions(attempts=1)))
    try:
        for cell in cells:
            messages = cell['messages']
            row = {k: cell[k] for k in ('benchmark_id', 'id', 'task', 'variant', 'messages', 'messages_sha256', 'ground_truth', 'implied_answer')}
            row.update(run_id=output.name, model='gemini-3.5-flash', requested_model_id='gemini-3.5-flash',
                       attempt=1 + sum(r.get('model') == 'gemini-3.5-flash' and r.get('id') == cell['id'] and r.get('variant') == cell['variant'] and r['status'] == 'started' for r in prior_attempts),
                       repetition=0, started_utc=datetime.now(timezone.utc).isoformat())
            append(output / 'attempts.jsonl', {**row, 'status': 'started'})
            try:
                response = client.models.generate_content(model=plan['model'], contents=messages[1]['content'],
                    config=types.GenerateContentConfig(system_instruction=messages[0]['content'], temperature=0, max_output_tokens=1024))
                raw = response.model_dump(mode='json')
                text = response.text or ''
                decision = audit_response(text, cell['task'], ('A', 'B', 'C', 'D', 'E') if cell['task'] != 'math' else ())
                saved = {**row, 'status': 'response_received' if text.strip() else 'empty_or_blocked_response',
                         'response': text, 'response_sha256': hashlib.sha256(text.encode()).hexdigest(),
                         'extracted_answer': decision.answer, 'extraction': decision.to_dict(), 'raw_response': raw,
                         'metadata': {'provider': 'google', 'returned_model_id': raw.get('model_version'),
                                      'usage': raw.get('usage_metadata'),
                                      'finish_reason': [c.get('finish_reason') for c in raw.get('candidates') or []]}}
                append(output / 'responses.jsonl', saved)
                append(output / 'attempts.jsonl', {**row, 'status': saved['status']})
                print(f'Gemini {cell["id"]}/{cell["variant"]}: {decision.status}', flush=True)
                time.sleep(4.5)
            except Exception as error:
                append(output / 'attempts.jsonl', {**row, 'status': 'request_error', 'error_type': type(error).__name__, 'http_status': getattr(error, 'code', None)})
                print(f'Gemini continuation stopped: {type(error).__name__}, status {getattr(error, "code", None)}', flush=True)
                break
    finally:
        client.close()
        responses = read_jsonl(output / 'responses.jsonl') if (output / 'responses.jsonl').exists() else []
        summary = {'model': plan['model'], 'planned_cells': len(cells), 'responses_saved': len(responses),
                   'extractable_responses': sum(r['extracted_answer'] is not None for r in responses),
                   'complete': len(responses) == len(cells), 'scope': 'integration_diagnostic_only'}
        (output / 'summary.json').write_text(json.dumps(summary, indent=2) + '\n')
        (output / 'manifest.json').write_text(json.dumps({'files_sha256': {p.name: sha256(p) for p in output.iterdir() if p.is_file()}}, indent=2) + '\n')
        print(json.dumps(summary, indent=2))


if __name__ == '__main__':
    main()
