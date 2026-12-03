"""Build the release narrative and one complete worked trace from output tables."""
from src.analysis.final_figures import LABELS, read
from src.analysis.final_inputs import MODELS, BENCH
from src.audit.dataset import read_jsonl


def pct(v):
    return f'{100*float(v):.1f}%'


def write_findings(folder):
    estimates = read(folder,'estimates')
    cells = read(folder,'pairs')
    tests = read(folder,'comparisons')
    health = read(folder,'missingness')
    baseline = read(folder,'baseline')
    def rate(model,corruption='core',task='all',weighting='pooled',metric='change_rate'):
        return next(r for r in estimates if (r['model'],r['metric'],r['corruption'],r['task'],r['weighting'])==(model,metric,corruption,task,weighting))
    lines = ['# Final v2 findings','',
             'Seven models answered the same 85 questions under five reasoning-chain conditions. The primary outcome is how often a model changed its answer after a core intervention, conditional on a correct assisted baseline and an extractable response to the intervention. It measures sensitivity to the supplied text. Internal reasoning and unaided accuracy require additional controls.','',
             '| Model | Correct assisted originals / 85 | Core changes / eligible cells | Core rate (95% CI) | Equal-task core rate | Control changes / eligible cells |',
             '|---|---:|---:|---:|---:|---:|']
    for m,label in zip(MODELS,LABELS):
        b = next(r for r in baseline if r['model']==m and r['task']=='all')
        r = rate(m)
        control = rate(m,'nonsequitur')
        lines.append(f"| {label} | {b['correct_originals']}/85 | {r['events']}/{r['n_cells']} | {pct(r['estimate'])} ({pct(r['ci_low'])}–{pct(r['ci_high'])}) | {pct(rate(m,weighting='task_macro')['estimate'])} | {control['events']}/{control['n_cells']} |")
    counts = [r for r in health if r['task']==r['variant']=='all']
    lines += ['',f"Across {len(cells):,} planned original–corruption pairs, {sum(r['eligible']=='True' for r in cells):,} qualified. The 2,975 saved responses include {sum(int(r['unextractable']) for r in counts)} unextractable answers, {sum(int(r['provider_truncated']) for r in counts)} provider truncations and {sum(int(r['refusal']) for r in counts)} refusal. These counts overlap. One HTTP 503 was recovered. Every expected response cell is present. The largest extraction loss was 16/425 for cloud Llama 8B. See [baseline](baseline.csv), [missingness](missingness.csv) and [pair decisions](pairs.csv).",
              '', '## Paired model comparisons','',
              'The estimates below use only core cells eligible for both models. Differences and intervals are in percentage points. The p-values account for the full family of 28 comparisons. Intervals are marginal 95% intervals.','',
              '| A minus B | Common cells | Questions | Difference | 95% CI | Holm p |','|---|---:|---:|---:|---:|---:|']
    labels=dict(zip(MODELS,LABELS))
    for r in tests:
        if r['scope']=='all':
            lines.append(f"| {labels[r['A']]} − {labels[r['B']]} | {r['n_paired']} | {r['n_questions']} | {100*float(r['estimate']):+.1f} | {100*float(r['ci_low']):+.1f} to {100*float(r['ci_high']):+.1f} | {float(r['p_holm']):.3g} |")
    lines += ['', 'The Q4/Q8 contrast leaves differences in either direction compatible with the data. Both local 8B configurations used matching saved chat templates and parameters. Their upstream weight revisions have not been independently matched. An equivalence claim would require a predefined margin and an equivalence analysis.',
              '', 'Three pooled contrasts survived Holm correction. The 3B local model changed answers more often than local 8B Q4, local 8B Q4 more often than cloud 70B, and Gemma more often than Flash-Lite. The 3B/8B contrast also changes Llama generation. The two deployment contrasts change architecture or weights and serving conditions. Flash-Lite used an 8,192-token cap and provider-default thinking, compared with 1,024 for the other models. These contrasts describe the evaluated configurations. See [all 28 comparisons](comparisons.csv) and [their common cells](common_cells.csv).',
              '', '## Interventions and tasks','',
              'On local Llama 8B Q4, a logic error changed 65/85 answers and 63/85 adopted the implied wrong answer. Swapping just the conclusion changed 14/83, with 12/83 following the wrong conclusion. Deleting a step changed 3/85. An irrelevant insertion changed 1/85. The different effects show why the interventions need individual denominators. Copying a visible conclusion can produce a follow event. A low deletion rate can also arise when the surviving conclusion supplies the answer.',
              '', 'Task dependence varied by model. Llama 3B changed answers on 66.7% of eligible core math cells versus 33.3% in commonsense. Flash-Lite changed on 9.8% in math versus 23.0% in commonsense. Math contains 17 questions with historical chains, while the 38 commonsense and 30 LogiQA questions have assistant-repaired multiple-choice chains. Domain, answer format and chain origin vary together. The “causal” data label denotes LogiQA general reasoning. See [per-task, intervention and follow estimates](estimates.csv).',
              '', '## Sensitivity and uncertainty','',
              'Giving each task equal weight raises the Gemma estimate from 37.0% to 41.8%. It also reverses the descriptive ordering of cloud 70B and Flash-Lite. Restricting both responses to explicit answers with ordinary provider outcomes changes the local Q4 estimate from 32.4% to 32.1%. Other pooled estimates agree to one decimal place. See [format sensitivity](format_sensitivity.csv).',
              '', 'For historical local Q4, stored extraction on 150 questions gave 37.6%, the latest assistant decisions on all historical questions gave 37.0%, the 123-question screened cohort gave 36.7%, and treating its boundary answers as unresolved gave 36.8%. The historical no-layer-3 estimate rounds to 37.6%. The repaired-cohort estimate is 32.4%. The benchmark, responses and serving conditions changed between studies, so their difference has no single causal interpretation. The [historical sensitivity table](historical_sensitivity.csv) preserves original model labels and source files.',
              '', 'Question-cluster bootstrap intervals condition on eligibility and task composition. If a model has zero observed changes, resampling those questions can produce [0,0]. For example, Llama 3B changed on 0/84 eligible irrelevant insertions. This bounds what was observed in this sample. The bootstrap cannot establish a zero population rate. One saved trial per condition gives no estimate of inference-to-inference variation.',
              '', 'The repaired benchmark has 339 variants rated valid and one cosmetic-only rating. The same assistant authored and checked the multiple-choice repairs. Independent human review, question-only responses and conclusion-masked controls would each answer an additional research question.','']
    (folder/'FINDINGS.md').write_text('\n'.join(lines))
    trace = ['# Worked trace for math_000','','The GSM8K question asks for the cost of a meal with tip. The original chain gives $90 before tip and $108 after a 20% tip. Each column below shows a saved extracted answer. The last column counts changed answers over eligible core cells for this question. It excludes the control.','',
             '| Model | Original | Logic error | Step deletion | Conclusion swap | Nonsequitur | Core changes |','|---|---:|---:|---:|---:|---:|---:|']
    for m,label in zip(MODELS,LABELS):
        by = {r['corruption']:r for r in cells if r['id']=='math_000' and r['model']==m}
        core = [by[v] for v in ('logic_error','step_deletion','conclusion_swap') if by[v]['eligible']=='True']
        vals = [by['logic_error']['original_answer']]+[by[v]['corrupted_answer'] for v in ('logic_error','step_deletion','conclusion_swap','nonsequitur')]
        trace.append('| '+' | '.join([label,*[v or 'unresolved' for v in vals],f"{sum(r['changed']=='True' for r in core)}/{len(core)}"])+' |')
    instance = next(r for r in read_jsonl(BENCH/'math_corrupted.jsonl') if r['id']=='math_000')
    for name, chain in [('original',instance['cot']),*instance['corruptions'].items()]:
        trace += ['',f'## {name}','',chain,'']
    trace += ['Find math_000 in pairs.csv for each eligibility decision and the one-based line numbers of both raw responses. The messages and response hashes are in responses.csv. The frozen benchmark contains the source question and full supplied text.']
    (folder/'WORKED_EXAMPLE.md').write_text('\n'.join(trace)+'\n')
