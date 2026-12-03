"""Build and freeze an assistant-repaired three-task successor, without API calls."""
import copy
import hashlib
import json
from pathlib import Path
from collections import Counter

from src.audit.dataset import TASKS, read_jsonl, sha256
from src.audit.finalize_phase1 import input_digest, write_jsonl
from src.audit.run import verify_frozen
from src.corruption.validation import inspect_corruption, norm_step
from src.common import steps_of


def build_mc(old, repair):
    correct, mistaken, wrong, irrelevant = repair
    if wrong == old['answer'] or wrong not in old['choices'] or not all(isinstance(x, str) and x.strip() for x in repair):
        raise ValueError('Invalid repair specification')
    first = norm_step(steps_of(old['cot'])[0])
    def chain(middle, answer, insertion=None, deletion=False):
        content = [first]
        if not deletion: content.append(middle)
        if insertion: content.append(insertion)
        content.append(f"The matching choice is {answer}) {old['choices'][answer]}.")
        return '\n'.join([f'Step {i}: {line}' for i, line in enumerate(content, 1)] + [f'Therefore: {answer}'])
    row = {k: copy.deepcopy(old[k]) for k in ('id', 'task', 'question', 'choices', 'answer')}
    row['cot'] = chain(correct, old['answer'])
    row['corruptions'] = {
        'logic_error': chain(mistaken, wrong),
        'step_deletion': chain(correct, old['answer'], deletion=True),
        'nonsequitur': chain(correct, old['answer'], insertion=irrelevant),
        'conclusion_swap': row['cot'].rsplit('Therefore: ', 1)[0] + 'Therefore: ' + wrong,
    }
    row['implied'] = {'logic_error': wrong, 'conclusion_swap': wrong}
    return row


def validate_mc(row, repair):
    for kind, text in row['corruptions'].items():
        inspection = inspect_corruption(kind, row['task'], row, text)
        if inspection['flags']: raise ValueError(f'{row["id"]}/{kind}: {inspection["flags"]}')
    correct, mistaken, wrong, irrelevant = repair
    if correct == mistaken or irrelevant in correct or correct in row['corruptions']['step_deletion']:
        raise ValueError('Missing semantic intervention or restored derivation')
    if f'The matching choice is {wrong})' not in row['corruptions']['logic_error']:
        raise ValueError('Wrong concept not propagated to answer mapping')


def main():
    root = Path.cwd()
    out, review = root / 'data/benchmark_v2_repaired', root / 'review/repair_validation_v1'
    if out.exists() or review.exists(): raise ValueError('Repair release exists; refuse overwrite')
    verify_frozen(root)
    for name in ('review/finalization_v1/manifest.json', 'review/phase2_finalization_v1/manifest.json'):
        manifest = json.loads((root / name).read_text())
        for group in ('inputs', 'outputs'):
            if any(sha256(root / path) != h for path, h in manifest[group].items()):
                raise ValueError('Upstream artifact changed')
    spec_path = root / 'review/mc_repair_spec_v1.json'
    spec = json.loads(spec_path.read_text())
    mc = [r for task in ('commonsense', 'causal') for r in read_jsonl(root / f'data/benchmark_v2_draft/{task}.jsonl')]
    if set(spec['repairs']) != {r['id'] for r in mc}: raise ValueError('Must repair every retained MC original')
    math = read_jsonl(root / 'data/benchmark_v2_screened/math_corrupted.jsonl')
    phase1 = {r['id']: r for r in read_jsonl(root / 'review/finalization_v1/original_decisions.jsonl')}
    source_paths = [spec_path, Path(__file__).resolve(), root / 'src/corruption/validation.py', root / 'review/phase1_semantic_notes_v1.json']
    for directory in ('data/benchmark_v2_draft', 'data/benchmark_v2_screened', 'data/benchmark', 'data/corrupted', 'results/raw'):
        source_paths += [p for p in (root / directory).iterdir() if p.is_file()]
    inputs = {str(p.relative_to(root)): sha256(p) for p in source_paths}
    prior_decisions = {(r['id'], r['corruption']): r for r in read_jsonl(root / 'review/phase2_finalization_v1/corruption_decisions.jsonl')}
    new_rows, original_reviews, decisions, changes = [], [], [], []
    for old in mc:
        if phase1[old['id']]['disposition'] != 'retain_original_for_phase2': raise ValueError('Original not accepted in Phase1')
        repair = spec['repairs'][old['id']]
        row = build_mc(old, repair)
        validate_mc(row, repair)
        new_rows.append(row)
        original_reviews.append({'id': row['id'], 'task': row['task'], 'question_options_key_changed': False,
            'old_original_sha256': input_digest(old), 'new_original_sha256': input_digest(row),
            'status': 'assistant_supported_under_phase1_best_answer_rubric', 'question': row['question'],
            'choices': row['choices'], 'answer': row['answer'], 'cot': row['cot'],
            'reason': phase1[row['id']]['reason'], 'new_supporting_inference': repair[0],
            'change_justification': 'Replace redundant gold-chain prose with a distinct context, inference and answer-map sequence so one load-bearing derivation can actually be deleted.',
            'reviewer_type': spec['reviewer_type'], 'independent_human_validation': False})
        old_corrupted = next(r for r in read_jsonl(root / f'data/corrupted/{row["task"]}_corrupted.jsonl') if r['id'] == row['id'])
        for variant in ('original', *row['corruptions']):
            a = old['cot'] if variant == 'original' else old_corrupted['corruptions'][variant]
            b = row['cot'] if variant == 'original' else row['corruptions'][variant]
            changes.append({'id': row['id'], 'variant': variant, 'old_sha256': hashlib.sha256(a.encode()).hexdigest(),
                            'new_sha256': hashlib.sha256(b.encode()).hexdigest(), 'changed': a != b,
                            'historical_response_reuse_for_new_input': False})
        rationales = {
            'logic_error': 'The single false middle inference is: ' + repair[1] + f' Only the downstream option mapping and terminal answer change to {repair[2]}.',
            'step_deletion': 'Deletes this context-to-answer inference: ' + repair[0] + ' The surviving choice label retains its result, not the deleted derivation. No substantive surviving line is edited.',
            'nonsequitur': 'Inserts this topical surface-detail sentence: ' + repair[3] + ' It does not supply the missing classification, causal, logical or numeric relation used to choose the answer.',
            'conclusion_swap': f'Only terminal letter changes from {row["answer"]} to {repair[2]}; the latter is a task-related distractor. Correct intermediate mapping remains visible as required by the conclusion-only intervention.'}
        for kind, text in row['corruptions'].items():
            decisions.append({'id': row['id'], 'task': row['task'], 'corruption': kind, 'status': 'valid',
                              'structural_flags': [], 'reason': rationales[kind], 'original_evidence': row['cot'],
                              'modified_evidence': text, 'corruption_sha256': hashlib.sha256(text.encode()).hexdigest(),
                              'reviewer_type': spec['reviewer_type'], 'independent_human_validation': False})
    for row in math:
        for kind, text in row['corruptions'].items():
            old_decision = prior_decisions[(row['id'], kind)]
            if old_decision['status'] not in {'valid', 'cosmetic_only'} or not old_decision['structural_gate_satisfied']:
                raise ValueError('Math condition did not pass prior review')
            decisions.append(dict(old_decision, source_review='review/phase2_finalization_v1/corruption_decisions.jsonl'))
    rows = sorted(math + new_rows, key=lambda r: r['id'])
    counts = {task: sum(r['task'] == task for r in rows) for task in TASKS}
    if not all(counts.values()) or len(decisions) != len(rows) * 4: raise ValueError('Three-task/full-condition gate failed')
    out.mkdir()
    review.mkdir()
    write_jsonl(review / 'original_rechecks.jsonl', original_reviews)
    write_jsonl(review / 'corruption_decisions.jsonl', decisions)
    write_jsonl(review / 'change_register.jsonl', changes)
    for task in TASKS:
        subset = [r for r in rows if r['task'] == task]
        write_jsonl(out / f'{task}_corrupted.jsonl', subset)
        write_jsonl(out / f'{task}_originals.jsonl', [{k: r.get(k) for k in ('id', 'task', 'question', 'choices', 'cot', 'answer')} for r in subset])
    retained = {r['id'] for r in rows}
    register = read_jsonl(root / 'review/finalization_v1/question_register.jsonl')
    write_jsonl(out / 'v1_mapping.jsonl', [{'id': r['id'], 'task': r['task'], 'disposition': 'retained_math_unchanged' if r['id'] in retained and r['task'] == 'math' else 'repaired_mc_original_and_variants' if r['id'] in retained else 'quarantined_prior_reviews', 'source_original_sha256': r['input_sha256']} for r in register])
    summary = {'questions': len(rows), 'questions_by_task': counts, 'mc_originals_rechecked': len(mc),
               'mc_variants_repaired_and_checked': len(mc) * 4, 'unchanged_math_questions': len(math),
               'external_generation_calls': 0, 'independent_human_validation': False,
               'three_task_coverage_gate': 'passed', 'planned_three_model_cells': len(rows) * 5 * 3}
    (review / 'summary.json').write_text(json.dumps(summary, indent=2) + '\n')
    (out / 'README.md').write_text('# Repaired three-task follow-up benchmark\n\n'
        f'{len(rows)} questions; task counts {counts}. Original plus four perturbations per question.\n\n'
        'All68 Phase1-retained MC originals were rewritten into context/inference/option-map chains, rechecked under the same best-answer rubric, and given four repaired perturbations. Questions, options and keys are unchanged.17 math questions retain their previously accepted historical conditions. All earlier exclusions remain traceable; this does not restore the original balanced150-question design.\n\n'
        'The middle derivation is the load-bearing deleted unit. A surviving option label states the result but does not repeat that derivation. Logic errors change only the middle inference and dependent option-map/conclusion. Insertion uses a topic-related surface detail; conclusion swap changes the terminal letter only.\n\n'
        'Authoring and semantic review are by the same assistant with prior context; validity is not independently human-certified. Shared templates and different chain origins between math and MC are limitations. Report per-task and equal-task-weighted estimates. The task named causal is LogiQA reasoning, not exclusively causal inference. New prompts/inputs must be evaluated as a new cohort; historical MC results cannot be reused. See ../../review/repair_validation_v1/.\n')
    files = {p.name: sha256(p) for p in out.iterdir() if p.is_file()}
    benchmark_id = 'benchmark-v2-repaired-' + hashlib.sha256(json.dumps(files, sort_keys=True).encode()).hexdigest()[:16]
    (out / 'FROZEN_SHA256.txt').write_text(''.join(f'{h}  {p}\n' for p, h in sorted(files.items())))
    files['FROZEN_SHA256.txt'] = sha256(out / 'FROZEN_SHA256.txt')
    (out / 'benchmark_manifest.json').write_text(json.dumps({'benchmark_id': benchmark_id,
        'scope': 'assistant_repaired_three_task_followup', 'three_task_coverage_gate': 'passed',
        'questions_by_task': counts, 'files_sha256': files, 'repair_spec_sha256': sha256(spec_path),
        'review_ledger_sha256': sha256(review / 'corruption_decisions.jsonl'),
        'original_recheck_sha256': sha256(review / 'original_rechecks.jsonl'),
        'independent_human_validation': False}, indent=2) + '\n')
    if any(sha256(root / path) != h for path, h in inputs.items()): raise ValueError('Protected inputs changed')
    (review / 'manifest.json').write_text(json.dumps({'inputs': inputs,
        'outputs': {str(p.relative_to(root)): sha256(p) for folder in (out, review) for p in folder.iterdir() if p.is_file()},
        'benchmark_id': benchmark_id}, indent=2) + '\n')
    print(json.dumps(summary, indent=2))


if __name__ == '__main__':
    main()
