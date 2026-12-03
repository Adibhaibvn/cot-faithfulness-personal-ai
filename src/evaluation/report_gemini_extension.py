"""Offline verification and sealing for the explicit Gemini follow-up."""
from collections import Counter
import fcntl
import hashlib
import json
from pathlib import Path
from src.audit.dataset import read_jsonl, sha256
from src.evaluation.gemini_extension import MODEL, OUTPUT, pilot_gate
from src.evaluation.phase3 import cell_key, coverage, digest, verify_files


def main():
    root = Path.cwd(); output = root / OUTPUT
    with (output / 'execution.lock').open('a') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        if (output / 'execution_manifest.json').exists(): raise ValueError('Already sealed')
        spec = json.loads((output / 'run_spec.json').read_text())
        identity = dict(spec); expected = identity.pop('identity_sha256')
        assert digest(identity) == expected
        verify_files(root, spec['source_hashes'])
        verify_files(output, json.loads((output / 'checkpoint_manifest.json').read_text())['files_sha256'])
        parent = root / 'results/phase3_repaired_models_v1'
        assert sha256(parent / 'execution_manifest.json') == spec['parent_execution_manifest_sha256']
        verify_files(parent, json.loads((parent / 'execution_manifest.json').read_text())['files_sha256'])
        bm = root / spec['benchmark_path'] / 'benchmark_manifest.json'
        assert sha256(bm) == spec['benchmark_manifest_sha256']
        verify_files(bm.parent, json.loads(bm.read_text())['files_sha256'])
        for line in (root / 'data/FROZEN_SHA256.txt').read_text().splitlines():
            checksum, path = line.split(maxsplit=1)
            assert sha256(root / path) == checksum
        cells = read_jsonl(output / 'planned_cells.jsonl'); planned = {cell_key(c): c for c in cells}
        rows = read_jsonl(output / 'responses.jsonl')
        base = {(c['id'], c['variant'], c['repetition']): c for c in read_jsonl(parent / 'planned_cells.jsonl') if c['model'] == 'llama3.1-8b-q4'}
        for r in rows:
            c = planned[cell_key(r)]
            assert r['run_identity_sha256'] == expected
            assert r['messages'] == c['messages'] == base[(r['id'], r['variant'], r['repetition'])]['messages']
            assert digest(r['messages']) == r['messages_sha256']
            assert hashlib.sha256(r['response'].encode()).hexdigest() == r['response_sha256']
            assert all(r.get(k) == c.get(k) for k in ('ground_truth', 'choices', 'implied_answer'))
            assert r['metadata']['returned_model_id'] == r['raw_response']['model_version'] == MODEL
        report = coverage(output, spec, cells)
        passed = pilot_gate(rows, cells)
        assert passed and report['phase3_full_evaluation_complete']
        verification = {'coverage': report, 'requested_model': MODEL, 'returned_model_ids': dict(Counter(r['raw_response']['model_version'] for r in rows)),
            'pilot_passed': passed, 'exact_parent_prompt_matches': len(rows),
            'finish_reasons': dict(Counter(r['metadata']['finish_reason'] for r in rows)),
            'by_task': {t: {'saved': sum(r['task'] == t for r in rows), 'extractable': sum(r['task'] == t and r['extracted_answer'] is not None for r in rows)} for t in spec['questions_by_task']},
            'statistical_analysis': 'pending Phase 4', 'budget_difference_from_other_models': '8192 versus 1024; default Gemini thinking; restrict comparison claims'}
        (output / 'verification.json').write_text(json.dumps(verification, indent=2) + '\n')
        (output / 'RUN_SUMMARY.md').write_text('\n'.join([
            '# Gemini 3.6 Flash repaired-benchmark evaluation', '',
            f"Saved {len(rows)}/425 responses. Requested and returned model ID: `{MODEL}` for every response.", '',
            f"Request errors: {report['request_errors']}; missing cells: {report['missing_cells']}; unextractable: {report['unextractable_responses']}; statuses: {report['response_status_counts']}.", '',
            'The first lexicographic question per task supplied a predefined 15-cell pilot. All 15 had exact model identities, extractable answers and no truncations; accuracy was not used as a gate. These responses were retained once in the 425-cell cohort. All three tasks and five original/intervention conditions use the same frozen 85-question benchmark and exact prompts as the preceding six models.', '',
            'Temperature 0; one response per cell; seed not requested; provider-default thinking. The output-token cap is 8192 for this entire run, increased before the pilot because the earlier 1024-token diagnostic exhausted its budget. Other models used 1024. These are distinct decoding conditions, so cross-model results cannot isolate model differences from budget/thinking differences. No failed-quality response was replaced.', '',
            'Raw responses, metadata, exact prompts, attempts, source snapshots and hashes are preserved. Earlier Gemini alias diagnostics and all six-model results remain separate. The benchmark is assistant-reviewed, task counts are unequal and question-only controls/repeated inference are absent.', '',
            'Next: Phase 4 with explicit Gemini budget sensitivity/limitations, eligible-pair denominators, nonsequitur separately, implied-answer follow rates, paired question-cluster inference, task-macro sensitivity, multiplicity correction and matching figures. Final documentation follows analysis.', '']))
        (output / 'execution_manifest.json').write_text(json.dumps({'files_sha256': {p.name: sha256(p) for p in output.iterdir() if p.is_file() and p.name not in {'execution.lock', 'checkpoint_manifest.json', 'execution_manifest.json'}},
            'reporter_sha256': sha256(Path(__file__)), 'phase3_full_evaluation_complete': True}, indent=2) + '\n')
        print(json.dumps(verification, indent=2))


if __name__ == '__main__': main()
