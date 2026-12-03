"""Verify/seal local extension and index the six-model follow-up cohort."""
import fcntl
import hashlib
import json
from pathlib import Path
from collections import Counter

from src.audit.dataset import read_jsonl, sha256
from src.evaluation.phase3 import cell_key, coverage, digest, verify_files


def main():
    root = Path.cwd()
    output = root / 'results/phase3_remaining_local_v2'
    parent = root / 'results/phase3_repaired_models_v1'
    combined = root / 'results/phase3_six_model_index_v1'
    if combined.exists(): raise ValueError('Six-model index already exists')
    with (output / 'execution.lock').open('a') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        if (output / 'execution_manifest.json').exists(): raise ValueError('Local extension already sealed')
        spec = json.loads((output / 'run_spec.json').read_text())
        identity = dict(spec)
        expected = identity.pop('identity_sha256')
        if digest(identity) != expected: raise ValueError('Run specification changed')
        verify_files(root, spec['source_hashes'])
        verify_files(output, json.loads((output / 'preparation_manifest.json').read_text())['files_sha256'])
        verify_files(output, json.loads((output / 'checkpoint_manifest.json').read_text())['files_sha256'])
        verify_files(parent, json.loads((parent / 'execution_manifest.json').read_text())['files_sha256'])
        original_spec = json.loads((parent / 'run_spec.json').read_text())
        for key in ('benchmark_id', 'benchmark_manifest_sha256', 'temperature', 'max_output_tokens', 'extractor_version', 'repetitions', 'question_only'):
            if spec[key] != original_spec[key]: raise ValueError(f'Incompatible follow-up protocols: {key}')
        bm_path = root / spec['benchmark_path'] / 'benchmark_manifest.json'
        if sha256(bm_path) != spec['benchmark_manifest_sha256']: raise ValueError('Benchmark changed')
        verify_files(bm_path.parent, json.loads(bm_path.read_text())['files_sha256'])
        cells = read_jsonl(output / 'planned_cells.jsonl')
        expected = {cell_key(c): c for c in cells}
        responses = read_jsonl(output / 'responses.jsonl')
        base_messages = {(r['id'], r['variant'], r['repetition']): r['messages'] for r in read_jsonl(parent / 'planned_cells.jsonl') if r['model'] == 'llama3.1-8b-q4'}
        for r in responses:
            planned = expected[cell_key(r)]
            if r['run_identity_sha256'] != spec['identity_sha256']: raise ValueError('Foreign run identity')
            if r['messages'] != planned['messages'] or r['messages'] != base_messages[(r['id'], r['variant'], r['repetition'])]:
                raise ValueError('Messages differ from parent cohort')
            if digest(r['messages']) != r['messages_sha256'] or hashlib.sha256(r['response'].encode()).hexdigest() != r['response_sha256']:
                raise ValueError('Response/prompt hash mismatch')
            if any(r.get(k) != planned.get(k) for k in ('ground_truth', 'choices', 'implied_answer')):
                raise ValueError('Label mismatch')
        report = coverage(output, spec, cells)
        models = []
        for model in spec['model_order']:
            group = [r for r in responses if r['model'] == model]
            model_identity = json.loads((output / f'{model}_identity.json').read_text())
            models.append({'model': model, 'requested_id': spec['models'][model]['id'],
                           'quantization': model_identity['details']['quantization_level'], 'digest': model_identity['digest'],
                           'saved': len(group), 'expected': 425, 'extractable': sum(r['extracted_answer'] is not None for r in group),
                           'statuses': dict(Counter(r['status'] for r in group)),
                           'finish_reasons': dict(Counter(r['metadata'].get('finish_reason') for r in group))})
        q4 = json.loads((parent / 'model_identity.json').read_text())['local']
        q8 = json.loads((output / 'llama3.1-8b-q8_identity.json').read_text())
        quantization_checks = {'Q4_format': q4['details']['quantization_level'], 'Q8_format': q8['details']['quantization_level'],
                               'chat_template_hash_match': q4['template_sha256'] == q8['template_sha256'],
                               'saved_parameters_match': q4['parameters'] == q8['parameters'],
                               'weight_revision_equivalence': 'not independently established from model aliases'}
        (output / 'verification.json').write_text(json.dumps({'coverage': report, 'models': models,
            'local_Q4_Q8_checks': quantization_checks,
            'exact_parent_prompt_equivalence_verified': len(responses), 'statistical_analysis': 'pending Phase4'}, indent=2) + '\n')
        lines = ['# Remaining local-model evaluation', '', 'Prepared 18 November 2026.', '',
                 '| Model | Quantization | Saved/planned | Extractable |', '|---|---|---:|---:|']
        lines += [f"| {m['model']} | {m['quantization']} | {m['saved']}/425 | {m['extractable']} |" for m in models]
        lines += ['', 'Order: Llama 3.2 3B, Llama 3.1 8B Q8, Gemma 2 9B. Requests were sequential with the model outermost. Each model first received a predefined 15-cell integration prefix covering all three tasks. These cells are retained once in its 425-cell cohort; no prompt tuning or answer-accuracy selection occurred. Prefix events are recorded in model_events.jsonl.', '',
                  'The same 85-question repaired benchmark, exact messages, temperature 0, seed 0, 1024-token cap and conservative extractor were used as in the preceding cohort. Model digests/templates and actual quantization labels were verified and recorded. Gemma is Q4_0, not Q4_K_M. No cloud or Gemini requests were made by this local extension.', '',
                  f"Total responses: {report['responses_received']}; missing: {report['missing_cells']}; API/transport errors: {report['request_errors']}; response categories: {report['response_status_counts']}; unextractable: {report['unextractable_responses']}.", '',
                  f"Local Q4/Q8 checks: {quantization_checks}. These support protocol comparability; they do not prove identical upstream weight revisions.", '',
                  'The older remaining-local-v1 directory is an unexecuted preparation snapshot superseded before inference. Use this v2 directory. Existing local 8B Q4 and OpenRouter responses were preserved and never rerun.', '',
                  'The six-model index links source records rather than overwriting or silently relabelling raw files. It preserves cohort/run identities. Model order and software provenance differ and are recorded; prompt/benchmark/decoding equivalence is checked. Hardware, serving determinism and identical underlying weight revisions must not be assumed solely from model names.', '',
                  'Next: Phase 4 across four local and two OpenRouter models, with paired Q4/Q8 comparisons, clustered uncertainty, task-macro sensitivity and explicit missingness. Gemini remains excluded; question-only controls and repeated trials have not been run. The benchmark is assistant-reviewed, has unequal task counts, and measures sensitivity to supplied reasoning rather than directly exposing internal faithfulness.', '']
        (output / 'RUN_SUMMARY.md').write_text('\n'.join(lines))
        (output / 'execution_manifest.json').write_text(json.dumps({'files_sha256': {
            p.name: sha256(p) for p in output.iterdir() if p.is_file() and p.name not in {'execution.lock', 'execution_manifest.json', 'checkpoint_manifest.json'}},
            'reporter_sha256': sha256(Path(__file__)), 'phase3_full_evaluation_complete': report['phase3_full_evaluation_complete']}, indent=2) + '\n')
        combined.mkdir()
        all_rows = []
        source_hashes = {}
        for folder in (parent, output):
            path = folder / 'responses.jsonl'
            source_hashes[str(path.relative_to(root))] = sha256(path)
            source_hashes[str((folder / 'execution_manifest.json').relative_to(root))] = sha256(folder / 'execution_manifest.json')
            for line, row in enumerate(read_jsonl(path), 1):
                all_rows.append({'model': row['model'], 'id': row['id'], 'variant': row['variant'], 'repetition': row['repetition'],
                                 'run_id': row['run_id'], 'run_identity_sha256': row['run_identity_sha256'],
                                 'source_file': str(path.relative_to(root)), 'source_line': line,
                                 'response_sha256': row['response_sha256'], 'messages_sha256': row['messages_sha256']})
        keys = [cell_key(r) for r in all_rows]
        if len(keys) != len(set(keys)): raise ValueError('Duplicate six-model cell')
        with (combined / 'response_index.jsonl').open('w') as stream:
            for r in all_rows: stream.write(json.dumps(r) + '\n')
        summary = {'models': dict(Counter(r['model'] for r in all_rows)), 'responses': len(all_rows),
                   'expected_responses': 2550, 'complete': len(all_rows) == 2550 and report['phase3_full_evaluation_complete'],
                   'benchmark_id': spec['benchmark_id'], 'Gemini_included': False, 'raw_records_copied_or_overwritten': False,
                   'sources_sha256': source_hashes}
        (combined / 'summary.json').write_text(json.dumps(summary, indent=2) + '\n')
        (combined / 'manifest.json').write_text(json.dumps({'files_sha256': {p.name: sha256(p) for p in combined.iterdir() if p.is_file()}, 'source_files_sha256': source_hashes}, indent=2) + '\n')
        print(json.dumps({'local_extension': report, 'models': models, 'six_model_summary': summary}, indent=2))


if __name__ == '__main__':
    main()
