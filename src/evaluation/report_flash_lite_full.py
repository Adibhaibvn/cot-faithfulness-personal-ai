"""Offline seal and source index for the completed Flash-Lite cohort."""
from collections import Counter
import fcntl
import hashlib
import json
from pathlib import Path
from src.audit.dataset import read_jsonl, sha256
from src.evaluation.flash_lite_full import MODEL, OUTPUT, PILOT, validate
from src.evaluation.phase3 import append, cell_key, coverage, digest, verify_files


def index_record(row, source, line):
    return {**{k: row[k] for k in ('model', 'id', 'variant', 'repetition', 'run_id', 'run_identity_sha256', 'response_sha256', 'messages_sha256')},
            'source_file': source, 'source_line': line}


def main():
    root = Path.cwd(); output = root / OUTPUT
    combined = root / 'results/phase3_seven_model_index_v1'
    if combined.exists(): raise ValueError('Seven-model index already exists')
    with (output / 'execution.lock').open('a') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        if (output / 'execution_manifest.json').exists(): raise ValueError('Already sealed')
        spec = validate(root, output)
        verify_files(output, json.loads((output / 'checkpoint_manifest.json').read_text())['files_sha256'])
        pending = read_jsonl(output / 'planned_cells.jsonl')
        report = coverage(output, spec, pending)
        if not report['phase3_full_evaluation_complete']: raise ValueError('410-cell continuation incomplete')
        full = read_jsonl(output / 'cohort_planned_cells.jsonl'); planned = {cell_key(c): c for c in full}
        source_paths = (root / PILOT / 'responses.jsonl', output / 'responses.jsonl')
        cohort = []; entries = []
        for source in source_paths:
            for line, row in enumerate(read_jsonl(source), 1):
                c = planned[cell_key(row)]
                if any(row.get(k) != c.get(k) for k in ('messages', 'ground_truth', 'choices', 'implied_answer')): raise ValueError('Input mismatch')
                if digest(row['messages']) != row['messages_sha256'] or hashlib.sha256(row['response'].encode()).hexdigest() != row['response_sha256']: raise ValueError('Response/prompt hash mismatch')
                if row['metadata']['returned_model_id'] != MODEL or row['raw_response'].get('model_version') != MODEL: raise ValueError('Model mismatch')
                if source == source_paths[1] and row['run_identity_sha256'] != spec['identity_sha256']: raise ValueError('Foreign new record')
                cohort.append(row); entries.append(index_record(row, str(source.relative_to(root)), line))
        if len(cohort) != 425 or len({cell_key(r) for r in cohort}) != 425 or set(map(cell_key, cohort)) != set(planned): raise ValueError('Cohort incomplete/duplicated')
        reuse = read_jsonl(output / 'reuse_ledger.jsonl')
        if len(reuse) != 15: raise ValueError('Reuse ledger incomplete')
        for ref in reuse:
            source = root / ref['source_file']; row = read_jsonl(source)[ref['source_line'] - 1]
            if sha256(source) != ref['source_file_sha256'] or row['run_id'] != ref['source_run_id'] or row['run_identity_sha256'] != ref['source_run_identity_sha256']: raise ValueError('Reuse lineage mismatch')
            if cell_key(row) != cell_key(ref) or row['response_sha256'] != ref['response_sha256']: raise ValueError('Reuse key mismatch')
        verification = {'model': MODEL, 'cohort_responses': 425, 'pilot_reused_unchanged': 15, 'new_responses': 410,
            'continuation_coverage': report, 'extractable_cohort_answers': sum(r['extracted_answer'] is not None for r in cohort),
            'cohort_statuses': dict(Counter(r['status'] for r in cohort)), 'finish_reasons': dict(Counter(r['metadata']['finish_reason'] for r in cohort)),
            'questions_by_task': {t: len({r['id'] for r in cohort if r['task'] == t}) for t in {r['task'] for r in cohort}},
            'returned_model_ids': dict(Counter(r['metadata']['returned_model_id'] for r in cohort)),
            'exact_input_and_response_hashes_verified': True, 'unverified_precision': True, 'analysis': 'pending Phase 4'}
        (output / 'verification.json').write_text(json.dumps(verification, indent=2) + '\n')
        for ref in entries: append(output / 'cohort_response_index.jsonl', ref)
        (output / 'RUN_SUMMARY.md').write_text('\n'.join([
            '# Gemini 3.5 Flash-Lite completed benchmark', '',
            '425 unique cells: 15 unchanged pilot responses plus 410 new responses. Pilot responses remain in their original file with original run identities; reuse_ledger.jsonl and cohort_response_index.jsonl record exact source lines, hashes and lineage.', '',
            f"Extractable answers: {verification['extractable_cohort_answers']}/425. Continuation request errors: {report['request_errors']}; missing cells: {report['missing_cells']}. Statuses: {verification['cohort_statuses']}. Finish reasons: {verification['finish_reasons']}.", '',
            'Every returned provider model identifier is gemini-3.5-flash-lite, matching the explicit request. Frozen benchmark and exact prompts match the earlier six-model cohort. There are 17 math, 38 commonsense and 30 LogiQA questions, each with five conditions. No benchmark or earlier raw response was modified.', '',
            'Generation: temperature 0, 8192-token cap, provider-default thinking, no seed, one trial. Other six models used a 1024-token cap; the decoding difference limits causal cross-model interpretation. Flash-Lite replaces the originally proposed Flash model as a documented scope change; prior Flash/3.6 diagnostics remain separate. No cloud numerical precision is established by model identity.', '',
            'Pacing: 15-second minimum interval, sequential calls; bounded two attempts/cell, 450 new-request ceiling, at least 60-second transient cooldown, 30-second minimum interval after 429, immediate daily-quota stop. Provider errors and attempts remain visible. The 500-RPD allowance is user-reported, not independently established. Measured latency_s includes pacing waits and must not be reported as pure provider inference latency.', '',
            'The three-task pilot was gated on format/identity/token completeness, not accuracy, and retained once. Quality failures are preserved rather than retried. This assistant-reviewed benchmark has unequal task counts; no question-only controls or repeated inference trials were collected.', '',
            'Next: Phase 4 eligible-pair metrics, separate nonsequitur control, implied-answer follow rates, paired question-cluster uncertainty and Holm correction, task-macro sensitivity, matching figures and reproducible release. Then final documentation and project walkthrough.', '']))
        (output / 'execution_manifest.json').write_text(json.dumps({'files_sha256': {p.name: sha256(p) for p in output.iterdir() if p.is_file() and p.name not in {'execution_manifest.json', 'execution.lock', 'checkpoint_manifest.json'}},
            'reporter_sha256': sha256(Path(__file__)), 'cohort_complete': True}, indent=2) + '\n')
        six = root / 'results/phase3_six_model_index_v1'
        seal = json.loads((six / 'manifest.json').read_text()); verify_files(six, seal['files_sha256'])
        verify_files(root, seal['source_files_sha256'])
        all_entries = read_jsonl(six / 'response_index.jsonl') + entries
        counts = Counter(r['model'] for r in all_entries)
        if len(all_entries) != 2975 or len({cell_key(r) for r in all_entries}) != 2975 or len(counts) != 7 or set(counts.values()) != {425}: raise ValueError('Seven-model grid invalid')
        sources = dict(seal['source_files_sha256'])
        for p in (*source_paths, output / 'execution_manifest.json', root / PILOT / 'manifest.json', six / 'manifest.json'):
            sources[str(p.relative_to(root))] = sha256(p)
        combined.mkdir()
        for ref in all_entries: append(combined / 'response_index.jsonl', ref)
        (combined / 'summary.json').write_text(json.dumps({'models': dict(counts), 'responses': 2975, 'complete': True,
            'benchmark_id': spec['benchmark_id'], 'Gemini_model': MODEL, 'Gemini_response_count': 425,
            'protocol_difference': 'Gemini 8192-token cap/default thinking; other models 1024-token cap',
            'raw_records_overwritten': False, 'sources_sha256': sources}, indent=2) + '\n')
        (combined / 'manifest.json').write_text(json.dumps({'files_sha256': {p.name: sha256(p) for p in combined.iterdir()}, 'source_files_sha256': sources}, indent=2) + '\n')
        print(json.dumps(verification, indent=2))


if __name__ == '__main__': main()
