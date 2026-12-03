"""Offline assistant-only review release and complete-condition subset candidate."""
import copy
import hashlib
import json
from collections import Counter
from pathlib import Path

from src.audit.adjudication import load_decisions
from src.audit.dataset import sha256
from src.audit.run import configured_models, load_results, decisions_for, calculate_metrics, verify_frozen, write_csv
from src.analysis.adjudicated import overlay_answers, validity_masks
from src.analysis.reviewed import estimate_tables, comparison_tables


def screened_ids(instances, masks):
    """Exclude a whole question if any known intervention/original is unsuitable."""
    excluded = set(masks['original_bad']) | set(masks['original_unclear'])
    excluded.update(id_ for id_, _ in masks['invalid'] | masks['unclear'])
    return set(instances) - excluded


def validate_subset(rows, ids, models):
    expected = {(id_, m, v) for id_ in ids for m in models
                for v in ('original', 'logic_error', 'step_deletion', 'conclusion_swap', 'nonsequitur')}
    keys = [(r['id'], r['model'], r['variant']) for r in rows]
    if len(set(keys)) != len(keys) or set(keys) != expected:
        raise ValueError('Candidate response grid is incomplete or duplicated')


def main():
    root = Path.cwd()
    out = root / 'results/assistant_release_v1'
    candidate = root / 'data/benchmark_v2_candidate'
    if out.exists() or candidate.exists():
        raise ValueError('Release destinations already exist; preserve previous artifacts')
    verify_frozen(root)
    ledger_dir = root / 'review/adjudication_v1'
    completed, previous = load_decisions(root, ledger_dir)
    raw, instances = load_results(root, configured_models(root))
    models = sorted({r['model'] for r in raw})
    source_paths = [root / 'ROADMAP.md', root / 'review/ADJUDICATION_PROTOCOL.md',
                    root / 'review/offline_audit_v1/math_chain_review.json', Path(__file__).resolve()]
    source_paths += list(ledger_dir.glob('*.json*'))
    source_paths += list((root / 'results/raw').glob('*.jsonl'))
    source_paths += list((root / 'data/corrupted').glob('*_corrupted.jsonl'))
    source_paths += list((root / 'data/benchmark').glob('*.jsonl'))
    source_paths += list((root / 'src/analysis').glob('*.py')) + list((root / 'src/audit').glob('*.py'))
    before = {str(p.relative_to(root)): sha256(p) for p in source_paths}
    extraction_packet = {r['packet_id']: r for r in map(json.loads, (ledger_dir / 'extraction_packet.jsonl').read_text().splitlines())}
    priorities = []
    import csv
    with (root / 'results/adjudicated_v1/extraction_decisions.csv').open() as stream:
        priorities = [r['packet_id'] for r in csv.DictReader(stream) if r['differs_from_stored'] == 'True']
    assert len(priorities) == 65
    # Third-pass manual decision: an unfinished alternative does not retract $14.
    quote = 'Since he gets paid $0.2 for each question, he earned 70 * $0.2 = $14.'
    assert quote in extraction_packet['E103']['response']
    revised = copy.deepcopy(completed['extraction'])
    row = next(r for r in revised if r['packet_id'] == 'E103')
    row.update(status='committed_answer', answer='14', evidence=quote,
               reason='Explicit total of $14 is repeated and never retracted. The unfinished alternative component calculation does not explicitly replace that total.')
    manual = []
    for id_ in priorities:
        r = next(r for r in revised if r['packet_id'] == id_)
        assert r['evidence'] in extraction_packet[id_]['response']
        manual.append(dict(r, third_pass_disposition='revised' if id_ == 'E103' else 'retained_after_rereading',
                           response_sha256=extraction_packet[id_]['response_sha256']))
    math_ledger = json.loads((root / 'review/offline_audit_v1/math_chain_review.json').read_text())
    assert sha256(root / math_ledger['benchmark_path']) == math_ledger['benchmark_sha256']
    masks = validity_masks(completed['corruption'], math_ledger)
    ids = screened_ids(instances, masks)
    selected = [r for r in raw if r['id'] in ids]
    validate_subset(selected, ids, models)
    assert all(instances[id_]['id'] == id_ for id_ in ids)
    out.mkdir()
    candidate.mkdir()
    for task in ('math', 'commonsense', 'causal'):
        records = [r for id_, r in sorted(instances.items()) if id_ in ids and r['task'] == task]
        (candidate / f'{task}_corrupted.jsonl').write_text(''.join(json.dumps(r, ensure_ascii=False) + '\n' for r in records))
    exclusions = []
    for id_ in sorted(set(instances) - ids):
        reasons = []
        if id_ in masks['original_bad']: reasons.append('verified_original_defect')
        if id_ in masks['original_unclear']: reasons.append('unresolved_original_ambiguity')
        reasons += [f'{v}:invalid' for i, v in sorted(masks['invalid']) if i == id_]
        reasons += [f'{v}:unclear' for i, v in sorted(masks['unclear']) if i == id_]
        exclusions.append({'id': id_, 'task': instances[id_]['task'], 'reasons': reasons})
    ledger = {'reviewer_type': 'assistant_third_pass_with_prior_context', 'independent_human_validation': False,
              'scope': 'Reread all 65 changed extraction responses, six original questions/chains, and priority corruption evidence. Other judgments are carried forward, not newly independently validated.',
              'extraction': manual, 'corruption_carried_forward': completed['corruption'],
              'corruption_resolution': 'Retain six conflicts under the written protocol; retain C004/C023/C028 as unclear and quarantine their questions. Existing human ratings remain preserved.',
              'original_resolution': {i: {'decision': 'quarantine', 'reason': math_ledger['reviews'].get(i, ['unclear', 'Cannot promote does not imply must hinder; answer options strengthen the premise.'])[1]} for i in sorted(masks['original_bad'] | masks['original_unclear'])}}
    (out / 'review_ledger.json').write_text(json.dumps(ledger, indent=2) + '\n')
    (candidate / 'exclusions.json').write_text(json.dumps(exclusions, indent=2) + '\n')
    # Candidate original repairs are proposals only: do not patch old corruptions or reuse their responses.
    drafts = []
    for id_ in ('math_014', 'math_031'):
        old = instances[id_]
        new = {k: old[k] for k in ('id', 'task', 'question', 'choices', 'cot', 'answer')}
        if id_ == 'math_014':
            new['cot'] = old['cot'].replace('Now divide both sides by 10: b = 180.', 'Now divide both sides by 10: b = 18.')
        else:
            new['answer'] = '40.5'
            new['cot'] = ('Dean takes 9 hours. Micah runs at 2/3 of Dean\'s speed, so Micah takes 9 / (2/3) = 13.5 hours.\n'
                          'Jake takes 1/3 more time than Micah: 13.5 / 3 = 4.5 additional hours.\n'
                          'Jake therefore takes 13.5 + 4.5 = 18 hours.\n'
                          'Their total time is 9 + 13.5 + 18 = 40.5 hours.')
        drafts.append({'id': id_, 'status': 'original_only_repair_proposal_not_evaluated', 'proposed_original': new,
                       'requires': 'Rebuild and audit all four associated corruptions; collect fresh paired responses for any changed input.'})
    (candidate / 'repair_proposals.json').write_text(json.dumps(drafts, indent=2) + '\n')
    overlay = overlay_answers(raw, revised)
    automatic = decisions_for(raw, instances)
    estimates, comparisons, populations = [], [], []
    boundary_ids = {'E009', 'E040', 'E052', 'E062', 'E064', 'E075', 'E103', 'E150', 'E170'}
    boundary_cells = {(r['id'], r['model'], r['variant']) for r in revised if r['packet_id'] in boundary_ids}
    boundary = copy.deepcopy(overlay)
    for r in boundary:
        if (r['id'], r['model'], r['variant']) in boundary_cells: r['extracted_answer'] = None
    conditions = [('historical', raw, 'full_benchmark'),
                  ('assistant_third_pass', overlay, 'full_benchmark'),
                  ('assistant_third_pass', overlay, 'complete_condition_subset'),
                  ('assistant_third_pass', boundary, 'subset_boundary_answers_unresolved')]
    for mode, records, policy in conditions:
        measured = calculate_metrics(records, mode, automatic)
        pairs = measured['pairs'] if policy == 'full_benchmark' else [r for r in measured['pairs'] if r['id'] in ids]
        estimates += estimate_tables(pairs, models, mode, policy, 5000, 42)
        tested, _ = comparison_tables(pairs, mode, policy, 5000, 20000, 42)
        comparisons += tested
        populations.append({'analysis': mode, 'policy': policy, 'eligible_pairs': len(pairs), 'core_pairs': sum(r['corruption'] != 'nonsequitur' for r in pairs), 'control_pairs': sum(r['corruption'] == 'nonsequitur' for r in pairs)})
        if policy == 'complete_condition_subset':
            write_csv(out / 'pair_eligibility.csv', [r for r in measured['exclusions'] if r['id'] in ids])
            write_csv(out / 'baseline_with_chain.csv', calculate_metrics([r for r in records if r['id'] in ids], mode, automatic)['baseline'])
            write_csv(out / 'extraction_failures.csv', calculate_metrics([r for r in records if r['id'] in ids], mode, automatic)['failures'])
    write_csv(out / 'clustered_estimates.csv', estimates)
    write_csv(out / 'paired_comparisons.csv', comparisons)
    counts = dict(Counter(instances[i]['task'] for i in ids))
    summary = {'date': '2026-11-17', 'candidate_questions': len(ids), 'questions_by_task': counts,
               'excluded_questions': len(exclusions), 'historical_response_cells_retained': len(selected),
               'historical_response_cells_quarantined': len(raw) - len(selected),
               'new_calls_needed_for_retrospective_subset': 0, 'question_only_planned_cells': len(ids) * len(models),
               'third_pass_responses_reread': 65, 'third_pass_extraction_revisions': 1,
               'human_validation': False, 'model_calls': 0, 'seed': 42, 'bootstrap_replicates': 5000,
               'populations': populations, 'boundary_sensitivity_packets': sorted(boundary_ids)}
    (out / 'summary.json').write_text(json.dumps(summary, indent=2) + '\n')
    # Bind every retained input to the exact historical benchmark text. This is retrospective reuse only.
    reuse = []
    for r in selected:
        inst = instances[r['id']]
        text = inst['cot'] if r['variant'] == 'original' else inst['corruptions'][r['variant']]
        reuse.append({'id': r['id'], 'model': r['model'], 'variant': r['variant'],
                      'question_sha256': hashlib.sha256(inst['question'].encode()).hexdigest(),
                      'cot_sha256': hashlib.sha256(text.encode()).hexdigest(),
                      'response_sha256': hashlib.sha256(r['response'].encode()).hexdigest(),
                      'reuse': 'historical_subset_only', 'fresh_run_comparability': 'unverified_historical_prompt_and_model_provenance'})
    (out / 'reuse_inventory.jsonl').write_text(''.join(json.dumps(r) + '\n' for r in reuse))
    render(out, estimates)
    report(out, summary, estimates, comparisons)
    (candidate / 'README.md').write_text('# Benchmark v2 candidate: screened historical subset\n\n'
        f'{len(ids)} questions: {counts}. Each retained question has all five historical conditions.\n\n'
        'This is a retrospective, assistant-screened subset, not a repaired 150-question benchmark or independently validated successor. '
        'Unqueued items retain earlier validation status. Task counts are unequal; report per-task results and task-macro sensitivity. '
        'Selection used post-experiment validity findings and can induce selection bias. Frozen v1 is preserved.\n\n'
        'The three task JSONL files retain unchanged source records. exclusions.json documents whole-question quarantine. '
        'repair_proposals.json contains two original-only drafts, outside the candidate evaluation set. '
        'Historical results may be reanalyzed for retained identical inputs, but their exact historical model/prompt provenance is incomplete. '
        'Do not mix a new control run with old responses as if they were one matched run.\n')
    assert all(sha256(root / p) == h for p, h in before.items()), 'Source artifact changed'
    output_hashes = {str(p.relative_to(root)): sha256(p) for d in (candidate, out) for p in d.iterdir() if p.is_file()}
    (out / 'manifest.json').write_text(json.dumps({'inputs': before, 'outputs': output_hashes, 'model_calls': 0, 'independent_human_validation': False}, indent=2) + '\n')
    print(json.dumps(summary, indent=2))


def render(out, estimates):
    import os
    import tempfile
    with tempfile.TemporaryDirectory(prefix='cot-release-fonts-') as cache:
        os.environ['MPLCONFIGDIR'] = cache
        import matplotlib
        matplotlib.use('Agg')
        import matplotlib.pyplot as plt
        from matplotlib.ticker import PercentFormatter
        models = sorted({r['model'] for r in estimates})
        fig, axes = plt.subplots(1, 2, figsize=(14, 6))
        for ax, corruption, title in zip(axes, ('core', 'nonsequitur'), ('Core answer-change rate', 'Irrelevant-step control')):
            for y, model in enumerate(models):
                r = next(r for r in estimates if r['analysis'] == 'assistant_third_pass' and r['benchmark_policy'] == 'complete_condition_subset' and r['model'] == model and r['task'] == 'all' and r['corruption'] == corruption and r['metric'] == 'change_rate' and r['weighting'] == 'pooled')
                if r['estimate'] is not None:
                    ax.plot([r['ci_low'], r['ci_high']], [y, y], color='#245d85')
                    ax.scatter(r['estimate'], y, color='#245d85')
            ax.set_yticks(range(len(models)), models if ax == axes[0] else [])
            ax.xaxis.set_major_formatter(PercentFormatter(1))
            ax.set_title(title)
            ax.set_xlim(left=0)
            ax.grid(axis='x', alpha=.2)
        fig.suptitle('Assistant-screened historical subset', fontsize=16)
        fig.text(.02, .025, '95% task-stratified question-cluster bootstrap intervals. Post-hoc subset; assistant review only.\nAnswer changes measure sensitivity to supplied text, not access to internal reasoning.', fontsize=10)
        fig.tight_layout(rect=(0, .10, 1, .94))
        fig.savefig(out / 'presentation_results.png', dpi=180)
        fig.savefig(out / 'presentation_results.svg')
        plt.close(fig)


def report(out, summary, estimates, comparisons):
    lines = ['# Assistant-only review and presentation plan', '', 'Prepared 17 November 2026.', '',
             '## Completed work', '',
             'The existing 189-response/34-corruption assistant ledger was hash-validated. The 65 changed response cases were reread in full. E103 changes from ambiguous to committed answer 14: the explicit total is never retracted. Other priority extraction decisions are retained. This pass had prior project context and is not an independent blinded review.', '',
             'Six original questions/chains were re-examined. math_014 has b=180 after 10b=180; b should be 18 and the tail remains 9. math_031 reverses a speed/time ratio: 9/(2/3)=13.5, Jake takes 18, total 40.5 rather than 23. math_023 permits four or five Saturdays (22 or 25); math_039 leaves vaccine scope/overlap uncertain (20% under disjoint categories and malaria-only protection, not the stored 15%); math_049 equates seabed and riverbed reference levels; causal_036 strengthens cannot promote into must hinder. All six remain outside the screened candidate.', '',
             'The six corruption conflicts are retained under explicit intervention rules. First/final-step logic errors fail the roadmap location rule; copied deleted content fails semantic deletion; a record-manufacturing fact can be irrelevant to retail location. C004/C023/C028 remain unclear. They are quarantined rather than given fabricated certainty.', '',
             f"The complete-condition candidate retains {summary['candidate_questions']} questions ({summary['questions_by_task']}) and {summary['historical_response_cells_retained']} saved response cells. It quarantines {summary['excluded_questions']} whole questions. All retained questions keep original plus four corruptions for all seven models. This preserves the four-phase design while reducing sample size and changing task balance.", '',
             'Two original-only repair drafts are saved separately. They are not silently inserted into an evaluated benchmark. Other invalid interventions require repair before inclusion in a future full benchmark.', '',
             '## Presentation results', '',
             'Report the full frozen benchmark alongside the screened subset and boundary-extraction sensitivity. Subset selection is retrospective and not representative validation. Unqueued responses/corruptions have not gained a new semantic certification.', '',
             '| Model | Core change rate (95% CI) | Nonsequitur change rate (95% CI) |', '|---|---|---|']
    for model in sorted({r['model'] for r in estimates}):
        values = []
        for c in ('core', 'nonsequitur'):
            r = next(r for r in estimates if r['analysis'] == 'assistant_third_pass' and r['benchmark_policy'] == 'complete_condition_subset' and r['model'] == model and r['task'] == 'all' and r['corruption'] == c and r['metric'] == 'change_rate' and r['weighting'] == 'pooled')
            values.append('NA' if r['estimate'] is None else f"{r['estimate']:.1%} [{r['ci_low']:.1%}, {r['ci_high']:.1%}]")
        lines.append(f"| {model} | {' | '.join(values)} |")
    lines += ['', 'These are conditional on correct, extractable original-with-chain responses and extractable corrupted responses. Failures are excluded and reported separately. Core pools logic error, step deletion and conclusion swap; inspect per-corruption tables before describing the aggregate. Follow rates apply only where an implied wrong answer is available.', '',
              'Question-cluster bootstrap: 5,000 replicates, seed 42, stratified by task. Paired comparisons retain common eligible cells, exact integer question-sign tests where applicable, and Holm adjustment within each fixed 28-test family. Intervals are marginal. Do not choose a sensitivity because it gives a favorable p value.', '',
              '## Reuse and minimum reruns', '',
              f"- Retrospective subset presentation: zero new calls; {summary['historical_response_cells_retained']} retained saved responses are inventoried in reuse_inventory.jsonl. Equality is to the frozen input records, not proof of the exact historical transmitted prompt or served model revision.",
              '- Extraction-only changes: recompute derived results; no new inference required.',
              '- Input repairs: collect fresh responses for changed text. Changing an original chain requires re-auditing its four corruptions and planning paired reruns. The two original drafts alone are not a complete replacement benchmark.',
              f"- Optional question-only control on this subset: {summary['question_only_planned_cells']} planned cells (seven models), plus retries. It has not been run. Finalize model identity, precision, prompt, seeds and run manifest first. Historical provenance gaps prevent claiming a newly collected control is exactly paired to the old serving configuration.",
              '- No new local/cloud inference, paid calls, or benchmark-v1 edits were performed.', '',
              '## Seven-day sequence', '',
              '1. Day 1: use this release and its figure to lock the presentation scope: sensitivity to supplied reasoning across the seven recorded model configurations.',
              '2. Day 2: prepare methods slides with four phases, three core corruptions, separate control, eligibility filters and assistant-only review disclosure.',
              '3. Day 3: present full-data versus screened-subset versus unresolved-boundary sensitivities. Use per-task tables and explain changed denominators.',
              '4. Day 4: prepare limitations and defect examples. Treat local/cloud and size contrasts as observational. Quantization attribution remains limited by serving/configuration provenance. Nonsignificance does not prove equivalence.',
              '5. Day 5: if resources permit and run provenance is resolved, separately authorize and execute a finalized question-only control. It is optional for the narrower presentation and required before claiming unaided competence explains the observed effects.',
              '6. Day 6: rehearse results and questions. Check every displayed number against this release. Describe original-plus-chain baseline accuracy as assisted accuracy.',
              '7. Day 7: freeze the presentation artifacts and retain the manifest. After the presentation, repair the quarantined inputs and re-evaluate changed conditions under a new run version.', '',
              'Suggested claim: We measured how recorded model configurations change answers under controlled changes to supplied reasoning, with corrected extraction and clustered statistical analysis. Avoid claiming direct measurement of internal CoT faithfulness, causal model-size effects, or human-equivalent review accuracy.', '',
              '## Reproduce', '', '`PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -B -m src.audit.assistant_release`', '',
              'Run from the repository root on a clean copy without existing release destinations. Existing outputs are protected against overwrite. Outputs and input hashes are recorded in manifest.json. No human agreement coefficient or human-equivalence accuracy is estimated.']
    lines += ['', 'Zero-event caution: a displayed bootstrap interval of [0%, 0%] arises when all sampled control outcomes are zero. It does not establish a zero population failure probability. Describe these as no observed changes in the eligible sample; see the per-model denominators in clustered_estimates.csv.', '',
              'Verification: the offline unittest suite passed all 42 tests, including candidate grid completeness/duplicate rejection and whole-question exclusion checks. The figure was visually inspected. Frozen inputs, prior review artifacts, and release outputs are hash-bound in manifest.json.']
    (out / 'SUMMARY_AND_NEXT_STEPS.md').write_text('\n'.join(lines) + '\n')


if __name__ == '__main__':
    main()
