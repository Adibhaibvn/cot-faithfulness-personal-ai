"""Offline Phase 1 finalization; no model clients, generation, or raw edits."""
import ast
from collections import Counter, defaultdict
import hashlib
import json
from pathlib import Path
import re
import unicodedata

from src.audit.dataset import TASKS, audit_dataset, read_jsonl, sha256
from src.audit.run import verify_frozen


def normalized_question(text):
    return ' '.join(re.findall(r'\w+', unicodedata.normalize('NFKC', text).casefold()))


def input_digest(row):
    fields = {k: row.get(k) for k in ('id', 'task', 'question', 'choices', 'cot', 'answer')}
    return hashlib.sha256(json.dumps(fields, sort_keys=True, ensure_ascii=False, separators=(',', ':')).encode()).hexdigest()


def validate_notes(candidate, notes):
    expected = {r['id'] for r in candidate if r['task'] != 'math'}
    if set(notes['notes']) != expected or not set(notes['quarantine']) <= expected:
        raise ValueError('Semantic notes must cover every MC candidate exactly once')
    for id_, labels in notes['quarantine'].items():
        if len(labels) != 3 or labels[0] not in {'clear', 'ambiguous', 'unclear'} or labels[1] not in {'valid', 'invalid', 'unclear'} or labels[2] not in {'supported', 'incorrect', 'unclear'}:
            raise ValueError(f'Invalid decision labels: {id_}')
    if any(not note.strip() for note in notes['notes'].values()):
        raise ValueError('Empty semantic rationale')


def duplicate_groups(rows):
    groups = defaultdict(list)
    for row in rows:
        groups[normalized_question(row['question'])].append(row['id'])
    return [ids for ids in groups.values() if len(ids) > 1]


def write_jsonl(path, rows):
    path.write_text(''.join(json.dumps(r, ensure_ascii=False) + '\n' for r in rows))


def run(root):
    root = Path(root).resolve()
    out, draft = root / 'review/finalization_v1', root / 'data/benchmark_v2_draft'
    if out.exists() or draft.exists():
        raise ValueError('Finalization artifacts exist; refuse to overwrite reviews')
    verify_frozen(root)
    candidate = [r for task in TASKS for r in read_jsonl(root / f'data/benchmark_v2_candidate/{task}_corrupted.jsonl')]
    originals = [r for task in TASKS for r in read_jsonl(root / f'data/benchmark/{task}.jsonl')]
    if len({r['id'] for r in candidate}) != len(candidate):
        raise ValueError('Duplicate candidate IDs')
    all_by_id = {r['id']: r for r in originals}
    if any(input_digest(r) != input_digest(all_by_id[r['id']]) for r in candidate):
        raise ValueError('Candidate original changed from frozen source')
    notes_path = root / 'review/phase1_semantic_notes_v1.json'
    notes = json.loads(notes_path.read_text())
    validate_notes(candidate, notes)
    paths = [notes_path, Path(__file__).resolve(), root / 'ROADMAP.md', root / 'FINAL_FOUR_PHASE_IMPLEMENTATION_PLAN.md']
    for folder in ('data/benchmark', 'data/corrupted', 'data/benchmark_v2_candidate', 'results/raw'):
        paths += list((root / folder).glob('*.json*'))
    paths += [root / 'src/dataset/curate.py', root / 'src/dataset/generate_gold_cots.py', root / 'src/evaluation/make_pilot.py', root / 'src/audit/dataset.py', root / 'review/offline_audit_v1/math_chain_review.json']
    before = {str(p.relative_to(root)): sha256(p) for p in paths}
    # Recompute unique source-content matches using local cache/source records only.
    audit = audit_dataset(root, Path.home() / '.cache/huggingface/datasets')
    lineage = {r['id']: r for r in audit['rows']}
    sources = {str(p): sha256(p) for p in set(audit['source_files'])}
    math_ledger = json.loads((root / 'review/offline_audit_v1/math_chain_review.json').read_text())
    decisions = []
    for r in candidate:
        id_ = r['id']
        if r['task'] == 'math':
            prior_status, reason = math_ledger['reviews'][id_]
            if prior_status != 'no_issue_observed':
                raise ValueError('Unresolved math original entered candidate')
            reason += ' Rechecked full question and intermediate steps in this pass.'
        else:
            reason = notes['notes'][id_]
        labels = notes['quarantine'].get(id_, ['clear', 'valid', 'supported'])
        decisions.append({'id': id_, 'task': r['task'], 'question_status': labels[0], 'chain_status': labels[1],
                          'key_status': labels[2], 'disposition': 'quarantine' if id_ in notes['quarantine'] else 'retain_original_for_phase2',
                          'reason': reason, 'evidence_question': r['question'], 'evidence_chain': r['cot'], 'choices': r.get('choices'),
                          'stored_answer': r['answer'], 'input_sha256': input_digest(r),
                          'reviewer_type': notes['reviewer_type'], 'independent_human_validation': False})
    retained = {d['id'] for d in decisions if d['disposition'] == 'retain_original_for_phase2'}
    previous = {r['id']: r['reasons'] for r in json.loads((root / 'data/benchmark_v2_candidate/exclusions.json').read_text())}
    by_decision = {d['id']: d for d in decisions}
    register = []
    for r in originals:
        source = lineage[r['id']]
        decision = by_decision.get(r['id'])
        register.append({**{k: r.get(k) for k in ('id', 'task', 'question', 'choices', 'cot', 'answer', 'cand_id')},
                         'input_sha256': input_digest(r), 'disposition': decision['disposition'] if decision else 'previously_quarantined',
                         'reason': decision['reason'] if decision else previous[r['id']],
                         'original_review_in_this_pass': decision is not None,
                         'source_dataset': {'math': 'openai/gsm8k:main', 'commonsense': 'tau/commonsense_qa', 'causal': 'LogiQA local upstream training file'}[r['task']],
                         'source_split': source['source_split'], 'source_id': source['source_id'] or None,
                         'source_index': source['source_index'], 'source_match_status': source['source_match_status'],
                         'source_path': source['source_path'], 'source_file_sha256': sources.get(source['source_path']),
                         'historical_dataset_revision': 'unknown', 'selection_seed_in_code': 42,
                         'generator': 'source human solution' if r['task'] == 'math' else 'llama3.3-70b-cloud specified by code; historical request metadata unknown'})
    # Pilot overlap is expected and measured, not labelled independent held-out validation.
    pilot = [r for task in TASKS for r in read_jsonl(root / f'data/corrupted/{task}_pilot.jsonl')]
    pilot_ids = {r['id'] for r in pilot}
    all_keys = {normalized_question(r['question']): r['id'] for r in originals}
    tree = ast.parse((root / 'src/dataset/generate_gold_cots.py').read_text())
    prompt = next(node.value.value for node in tree.body if isinstance(node, ast.Assign) and any(isinstance(t, ast.Name) and t.id == 'PROMPT' for t in node.targets))
    example = prompt.split('Example:\nQuestion: ', 1)[1].split('\nChoices:', 1)[0]
    candidates = [r for task in ('commonsense', 'causal') for r in read_jsonl(root / f'data/benchmark/{task}_candidates.jsonl')]
    leakage = {'normalized_duplicate_groups_all_150': duplicate_groups(originals),
               'normalized_duplicate_groups_retained': duplicate_groups([r for r in originals if r['id'] in retained]),
               'pilot_question_count': len(pilot_ids), 'pilot_overlap_with_v1': sorted(pilot_ids & set(all_by_id)),
               'pilot_overlap_with_phase1_retained': sorted(pilot_ids & retained),
               'gold_generation_fixed_example': example, 'fixed_example_overlap_id': all_keys.get(normalized_question(example)),
               'candidate_bank_overlap_with_final_originals': sum(normalized_question(r['question']) in all_keys for r in candidates),
               'interpretation': 'Candidate-bank overlap is curation lineage, not independent validation. Pilot overlaps final inputs; historical tuning chronology unknown. Fixed-example scan covers the inspected gold-generation prompt, not undocumented external development. Near-duplicates and pretraining contamination are not certified absent.',
               'public_pretraining_contamination': 'potential risk; not measurable from these artifacts'}
    out.mkdir(parents=True)
    draft.mkdir()
    write_jsonl(out / 'question_register.jsonl', register)
    write_jsonl(out / 'original_decisions.jsonl', decisions)
    for task in TASKS:
        write_jsonl(draft / f'{task}.jsonl', [{k: r.get(k) for k in ('id', 'task', 'question', 'choices', 'cot', 'answer', 'cand_id')} for r in originals if r['id'] in retained and r['task'] == task])
    repairs = root / 'data/benchmark_v2_candidate/repair_proposals.json'
    (draft / 'repair_proposals.json').write_text(repairs.read_text())
    (out / 'leakage_checks.json').write_text(json.dumps(leakage, indent=2) + '\n')
    summary = {'phase': 1, 'candidate_originals_reviewed': len(decisions), 'mc_originals_reviewed': len(notes['notes']),
               'register_rows': len(register), 'retained_originals': len(retained),
               'retained_by_task': dict(Counter(r['task'] for r in originals if r['id'] in retained)),
               'new_quarantines': sorted(notes['quarantine']), 'previous_quarantines': len(previous),
               'unique_local_source_matches': audit['summary']['unique_source_matches'],
               'independent_human_validation': False, 'model_calls': 0,
               'phase1_gate': 'completed_for_assistant_screened_route', 'phase2_gate': 'pending_semantic_review_of_all_retained_corruptions'}
    (out / 'summary.json').write_text(json.dumps(summary, indent=2) + '\n')
    (out / 'PHASE1_SUMMARY.md').write_text('# Phase 1 finalization\n\n'
        f"Reviewed all {len(decisions)} candidate originals, including {len(notes['notes'])} multiple-choice questions/chains. Retained {len(retained)} originals: {summary['retained_by_task']}. Newly quarantined {len(notes['quarantine'])}; preserved {len(previous)} earlier quarantines.\n\n"
        'The 150-row question register contains text, choices, chain/key, source index/ID where available, source hashes, input hashes and disposition. Original decisions cover the 123 starting candidates, with complete question/chain evidence and individual rationales.\n\n'
        'New findings include overlapping commonsense choices, incomplete translated alternatives, unsupported stronger inferences, and inconsistent original reasoning. Quarantines include both verified textual defects and subjective ambiguity risks; consult the separate question/chain/key labels. They do not establish that every source gold key is wrong. Retained commonsense items use the declared best-answer convention and keep wording/assumption caveats in their notes.\n\n'
        f"Fresh local source matching recovered {audit['summary']['unique_source_matches']}/150 unique matches. Historical revisions and request metadata remain unknown. Normalized duplicate groups: {leakage['normalized_duplicate_groups_all_150']}. Pilot overlaps {len(pilot_ids & set(all_by_id))} historical questions and {len(pilot_ids & retained)} retained questions. The fixed gold-generation example matches {leakage['fixed_example_overlap_id']}; this is a bounded scan, not proof of no development/pretraining leakage.\n\n"
        'The draft directory contains unchanged retained originals only. The two existing math repair proposals remain outside that set and still need four compatible perturbations and fresh evaluation where inputs change. Frozen inputs, raw responses, old candidate and old analyses are preserved.\n\n'
        'Next: Phase 2 must review all four perturbations for each retained original, propagate these exclusions, and freeze a distinct benchmark. Existing 123-question figures are historical candidate results; they do not describe this smaller Phase 1 population. Recompute final results only after the final Phase 2/3 cohort decisions.\n\n'
        'Reproduce on a clean copy without these output directories: `.venv/bin/python -B -m src.audit.finalize_phase1`. Outputs refuse overwrite. Review is assistant-only with prior context; no human-equivalence claim or new API/local-model calls.\n')
    (draft / 'README.md').write_text('# Phase 1 originals draft\n\nOriginals only; not a frozen or evaluated benchmark. See ../../review/finalization_v1/PHASE1_SUMMARY.md. Four compatible corruptions per retained question require Phase 2 review. Do not use the legacy runner directly: it reads frozen v1 paths. Repair proposals are not members of the retained set.\n')
    if any(sha256(root / p) != h for p, h in before.items()):
        raise ValueError('Protected inputs changed')
    manifest = {'inputs': before, 'local_source_files': sources, 'outputs': {str(p.relative_to(root)): sha256(p) for folder in (out, draft) for p in folder.iterdir() if p.is_file()},
                'reviewer_type': notes['reviewer_type'], 'independent_human_validation': False, 'model_calls': 0}
    (out / 'manifest.json').write_text(json.dumps(manifest, indent=2) + '\n')
    print(json.dumps(summary, indent=2))
    return summary


if __name__ == '__main__':
    run(Path.cwd())
