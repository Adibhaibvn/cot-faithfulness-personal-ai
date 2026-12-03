"""Hash-bound full-coverage semantic decisions and a screened diagnostic freeze.

No inference, repair generation, historical mutation, or analysis recomputation.
"""
from collections import Counter
import difflib
import hashlib
import json
from pathlib import Path

from src.audit.dataset import TASKS, read_jsonl, sha256
from src.audit.finalize_phase1 import input_digest, write_jsonl
from src.audit.phase2 import rating_evidence
from src.audit.run import verify_frozen
from src.common import steps_of
from src.corruption.validation import TYPES, inspect_corruption, norm_step, VERSION

STATUS = {'V': 'valid', 'C': 'cosmetic_only', 'P': 'invalid_protocol', 'S': 'invalid_semantics', 'U': 'unclear'}
ORDER = ('logic_error', 'step_deletion', 'nonsequitur', 'conclusion_swap')


def validate_reviews(instances, ledger):
    if set(ledger['reviews']) != set(instances) or tuple(ledger['order']) != ORDER:
        raise ValueError('Review scope/order does not match all Phase 1 originals')
    if ledger.get('independent_human_validation') is not False:
        raise ValueError('Assistant review must retain its real provenance')
    for id_, entries in ledger['reviews'].items():
        if len(entries) != 4:
            raise ValueError(f'Incomplete four-condition review: {id_}')
        for entry in entries:
            code, separator, reason = entry.partition(':')
            if code not in STATUS or not separator or not reason.strip():
                raise ValueError(f'Missing status/evidence rationale: {id_}')


def complete_question_ids(decisions):
    groups = {}
    for d in decisions:
        group = groups.setdefault(d['id'], {})
        if d['corruption'] in group:
            raise ValueError('Duplicate review key')
        group[d['corruption']] = d
    return {id_ for id_, group in groups.items() if set(group) == set(TYPES)
            and all(d['status'] in {'valid', 'cosmetic_only'} and d['structural_gate_satisfied'] for d in group.values())}


def checked_hashes(root, manifest):
    for group in ('inputs', 'outputs'):
        for name, expected in manifest[group].items():
            if sha256(root / name) != expected:
                raise ValueError(f'Stale upstream artifact: {name}')


def run(root):
    root = Path(root).resolve()
    output = root / 'review/phase2_finalization_v1'
    frozen_dir = root / 'data/benchmark_v2_screened'
    if output.exists() or frozen_dir.exists():
        raise ValueError('Phase 2 release exists; refuse overwrite')
    frozen_v1 = verify_frozen(root)
    upstream = root / 'review/finalization_v1/manifest.json'
    checked_hashes(root, json.loads(upstream.read_text()))
    draft = {r['id']: r for task in TASKS for r in read_jsonl(root / f'data/benchmark_v2_draft/{task}.jsonl')}
    instances = {r['id']: r for task in TASKS for r in read_jsonl(root / f'data/corrupted/{task}_corrupted.jsonl')}
    if not set(draft) <= set(instances) or any(input_digest(r) != input_digest(instances[id_]) for id_, r in draft.items()):
        raise ValueError('Draft does not match historical original inputs')
    ledger_path = root / 'review/phase2_semantic_notes_v1.json'
    ledger = json.loads(ledger_path.read_text())
    validate_reviews(draft, ledger)
    ratings, rating_summary = rating_evidence(root, instances)
    source_paths = [upstream, ledger_path, Path(__file__).resolve(), root / 'src/corruption/validation.py',
                    root / 'ROADMAP.md', root / 'FINAL_FOUR_PHASE_IMPLEMENTATION_PLAN.md',
                    root / 'review/adjudication_v1/judgments.json', root / 'review/adjudication_v1/source_map.json']
    for relative in ('data/benchmark', 'data/corrupted', 'data/benchmark_v2_draft', 'results/raw', 'review/finalization_v1'):
        source_paths += [p for p in (root / relative).iterdir() if p.is_file()]
    source_paths += [root / f'review/{name}.csv' for name in ('corruption_sample', 'ratings_aditya', 'ratings_varun')]
    inputs = {str(p.relative_to(root)): sha256(p) for p in source_paths}
    previous = json.loads((root / 'review/adjudication_v1/judgments.json').read_text())
    mapping = json.loads((root / 'review/adjudication_v1/source_map.json').read_text())
    old = {(mapping['corruption'][key]['id'], mapping['corruption'][key]['corruption']): v for key, v in previous['corruption'].items()}
    decisions = []
    for id_, inst in sorted(draft.items()):
        full = instances[id_]
        a = [norm_step(x) for x in steps_of(inst['cot'])]
        for ctype, assessment in zip(ORDER, ledger['reviews'][id_]):
            code, reason = assessment.split(':', 1)
            text = full['corruptions'][ctype]
            structural = inspect_corruption(ctype, inst['task'], full, text)
            b = [norm_step(x) for x in steps_of(text)]
            delta = [{'operation': tag, 'original_lines': a[i:j], 'modified_lines': b[x:y]}
                     for tag, i, j, x, y in difflib.SequenceMatcher(a=a, b=b, autojunk=False).get_opcodes() if tag != 'equal']
            status = STATUS[code]
            # Only the two inspected cosmetic normalizations can satisfy the gate with literal flags.
            cosmetic = (id_, ctype) in {('math_004', 'logic_error'), ('math_022', 'step_deletion'), ('commonsense_021', 'nonsequitur')}
            waiver = bool(structural['flags'] and cosmetic and status == 'cosmetic_only')
            if waiver and set(structural['flags']) - {'first_step_changed', 'not_pure_nonfinal_deletion', 'not_pure_middle_insertion'}:
                raise ValueError('Unexpected structural flag cannot be waived')
            if structural['flags'] and status == 'valid':
                raise ValueError(f'Valid decision conflicts with structural flags: {id_}/{ctype}')
            prior = old.get((id_, ctype))
            decisions.append({'id': id_, 'task': inst['task'], 'corruption': ctype, 'status': status,
                              'reason': reason.strip(), 'structural_flags': structural['flags'],
                              'structural_gate_satisfied': not structural['flags'] or waiver,
                              'cosmetic_waiver': waiver, 'validator_version': VERSION,
                              'input_sha256': input_digest(inst), 'corruption_sha256': hashlib.sha256(text.encode()).hexdigest(),
                              'question': inst['question'], 'choices': inst.get('choices'),
                              'original_evidence': inst['cot'], 'modified_evidence': text, 'changed_spans': delta,
                              'ground_truth': inst['answer'], 'stored_implied_answer': full.get('implied', {}).get(ctype),
                              'parsed_implied_answer': structural['implied_answer'],
                              'historical_human_rating': ratings.get((id_, ctype)),
                              'previous_assistant_decision': prior,
                              'disagrees_with_previous_assistant': prior is not None and prior[0] != status,
                              'reviewer_type': ledger['reviewer_type'], 'independent_human_validation': False})
    if len(decisions) != len(draft) * 4:
        raise ValueError('Incomplete semantic review grid')
    retained = complete_question_ids(decisions)
    counts = {task: sum(draft[i]['task'] == task for i in retained) for task in TASKS}
    three_tasks = all(counts.values())
    summary = {'phase': 2, 'originals_entering': len(draft), 'variants_reviewed': len(decisions),
               'semantic_status_counts': dict(Counter(d['status'] for d in decisions)),
               'structural_flagged': sum(bool(d['structural_flags']) for d in decisions),
               'cosmetic_structural_waivers': sum(d['cosmetic_waiver'] for d in decisions),
               'retained_questions': len(retained), 'retained_by_task': counts,
               'newly_quarantined_questions': len(draft) - len(retained),
               'frozen_variants': len(retained) * 4, 'historical_response_cell_inventory': len(retained) * 5 * 7,
               'three_task_coverage_gate': 'passed' if three_tasks else 'failed_requires_repairs_before_full_study',
               'freeze_scope': 'assistant_screened_diagnostic_subset', 'model_calls': 0, 'independent_human_validation': False,
               'previous_assistant_disagreements': sum(d['disagrees_with_previous_assistant'] for d in decisions)}
    output.mkdir()
    frozen_dir.mkdir()
    write_jsonl(output / 'corruption_decisions.jsonl', decisions)
    defects = [{**{k: d[k] for k in ('id', 'task', 'corruption', 'status', 'reason', 'corruption_sha256', 'changed_spans')},
                'disposition': 'quarantine_whole_question', 'repair_attempted': False,
                'required_action': 'Repair candidate in new version and repeat structural/semantic validation; unchanged historical response is not evaluation of repaired text.'}
               for d in decisions if d['status'] not in {'valid', 'cosmetic_only'}]
    write_jsonl(output / 'defect_and_repair_register.jsonl', defects)
    prior_exclusions = read_jsonl(root / 'review/finalization_v1/question_register.jsonl')
    lineage = []
    for r in prior_exclusions:
        id_ = r['id']
        failures = [{'corruption': d['corruption'], 'status': d['status'], 'reason': d['reason']} for d in decisions if d['id'] == id_ and d['status'] not in {'valid', 'cosmetic_only'}]
        lineage.append({'id': id_, 'task': r['task'], 'v1_input_sha256': r['input_sha256'],
                        'phase1_disposition': r['disposition'], 'phase2_disposition': 'retained_unchanged' if id_ in retained else 'quarantined',
                        'phase2_reasons': failures, 'historical_input_changed': False})
    write_jsonl(frozen_dir / 'v1_mapping.jsonl', lineage)
    for task in TASKS:
        rows = [instances[i] for i in sorted(retained) if draft[i]['task'] == task]
        write_jsonl(frozen_dir / f'{task}_corrupted.jsonl', rows)
        write_jsonl(frozen_dir / f'{task}_originals.jsonl', [draft[r['id']] for r in rows])
    (output / 'summary.json').write_text(json.dumps(summary, indent=2) + '\n')
    warning = ('All three tasks remain represented.' if three_tasks else
               'The full three-task study is NOT ready for Phase 3. No causal question passed all four semantic gates. This diagnostic subset must not replace the original three-task design without repair or an explicit scientific scope change.')
    (output / 'PHASE2_SUMMARY.md').write_text('# Phase 2 finalization\n\n'
        f"All {len(decisions)} variants of {len(draft)} Phase 1 originals received explicit assistant semantic decisions plus structural checks. Status counts: {summary['semantic_status_counts']}.\n\n"
        f"Retained {len(retained)} complete questions: {counts}. Quarantined {len(draft)-len(retained)} whole questions. {warning}\n\n"
        'The review identified inconsistent arithmetic propagation (including 35/3 followed by an unexplained integer, and 925*2/7 stated as265), intervention-revealing language, arbitrary MC conclusions, redundant/non-load-bearing deletions, implausible wrong-answer categories, and relevant rather than irrelevant controls. Some judgments are subjective uncertainty decisions, not verified factual defects. Full evidence and rationales are in corruption_decisions.jsonl.\n\n'
        'The primary requirements remain unchanged: middle-step error with consistent propagation, one load-bearing deletion, one contextually plausible irrelevant insertion, and a plausible wrong conclusion. A copied downstream numeric operand alone is not restoration of its deleted derivation. Exact text flags are retained; three specifically reviewed cosmetic edits have explicit waivers rather than silent validator changes.\n\n'
        'Prior assistant judgments and historical human ratings are retained alongside each new decision. This pass had prior context and is not independent human validation. The earlier C004/C023/C028 uncertainties remain excluded upstream; they have not been promoted to valid. No inter-rater coefficient is invented.\n\n'
        'The freeze contains unchanged historical records only and is labelled diagnostic. Empty task files, if any, are deliberate and explained by the coverage gate. v1_mapping.jsonl accounts for all150 historical questions. The two Phase 1 math repair proposals remain separate; no repairs were generated or marked successful in this pass.\n\n'
        'Next: resolve the coverage failure by repairing/rebuilding unsuitable MC interventions in a new candidate version, with the same rubric, then recheck all four conditions. Changing original chains must return through Phase 1. Only then begin the full Phase 3 evaluation. In parallel, Phase 3 runner/provenance improvements can be implemented offline. Old figures remain historical and are not updated results for this freeze.\n\n'
        'Reproduce in a clean copy without these output directories: `.venv/bin/python -B -m src.audit.finalize_phase2`. No API or local-model calls. Existing destinations refuse overwrite.\n')
    (frozen_dir / 'README.md').write_text('# Assistant-screened diagnostic benchmark freeze\n\n'
        f"{len(retained)} questions, task counts {counts}; original plus four perturbations per question.\n\n{warning}\n\n"
        'This is a post-hoc screened subset with assistant-only validation, not a repaired150-question benchmark. Original/corrupted records are unchanged. See ../../review/phase2_finalization_v1/PHASE2_SUMMARY.md and the full defect register. Do not run the legacy evaluator against this folder without explicit benchmark/version support. Historical response reuse needs Phase 3 provenance decisions.\n')
    hashes = {p.name: sha256(p) for p in frozen_dir.iterdir() if p.is_file()}
    (frozen_dir / 'FROZEN_SHA256.txt').write_text(''.join(f'{h}  {name}\n' for name, h in sorted(hashes.items())))
    benchmark_id = 'benchmark-v2-screened-' + hashlib.sha256(json.dumps(hashes, sort_keys=True).encode()).hexdigest()[:16]
    (frozen_dir / 'benchmark_manifest.json').write_text(json.dumps({'benchmark_id': benchmark_id,
        'scope': summary['freeze_scope'], 'three_task_coverage_gate': summary['three_task_coverage_gate'],
        'questions_by_task': counts, 'files_sha256': hashes, 'v1_frozen_sha256': frozen_v1,
        'semantic_ledger_sha256': sha256(ledger_path), 'phase1_manifest_sha256': sha256(upstream),
        'reviewer_type': ledger['reviewer_type'], 'independent_human_validation': False}, indent=2) + '\n')
    if any(sha256(root / p) != h for p, h in inputs.items()):
        raise ValueError('Protected inputs changed during finalization')
    verify_frozen(root)
    (output / 'manifest.json').write_text(json.dumps({'inputs': inputs,
        'outputs': {str(p.relative_to(root)): sha256(p) for folder in (output, frozen_dir) for p in folder.iterdir() if p.is_file()},
        'historical_human_audit': rating_summary, 'benchmark_id': benchmark_id, 'model_calls': 0,
        'independent_human_validation': False}, indent=2) + '\n')
    print(json.dumps(summary, indent=2))
    return summary


if __name__ == '__main__':
    run(Path.cwd())
