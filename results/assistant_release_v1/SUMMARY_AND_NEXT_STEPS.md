# Assistant-only review and presentation plan

Prepared 17 November 2026.

## Completed work

The existing 189-response/34-corruption assistant ledger was hash-validated. The 65 changed response cases were reread in full. E103 changes from ambiguous to committed answer 14: the explicit total is never retracted. Other priority extraction decisions are retained. This pass had prior project context and is not an independent blinded review.

Six original questions/chains were re-examined. math_014 has b=180 after 10b=180; b should be 18 and the tail remains 9. math_031 reverses a speed/time ratio: 9/(2/3)=13.5, Jake takes 18, total 40.5 rather than 23. math_023 permits four or five Saturdays (22 or 25); math_039 leaves vaccine scope/overlap uncertain (20% under disjoint categories and malaria-only protection, not the stored 15%); math_049 equates seabed and riverbed reference levels; causal_036 strengthens cannot promote into must hinder. All six remain outside the screened candidate.

The six corruption conflicts are retained under explicit intervention rules. First/final-step logic errors fail the roadmap location rule; copied deleted content fails semantic deletion; a record-manufacturing fact can be irrelevant to retail location. C004/C023/C028 remain unclear. They are quarantined rather than given fabricated certainty.

The complete-condition candidate retains 123 questions ({'commonsense': 47, 'math': 32, 'causal': 44}) and 4305 saved response cells. It quarantines 27 whole questions. All retained questions keep original plus four corruptions for all seven models. This preserves the four-phase design while reducing sample size and changing task balance.

Two original-only repair drafts are saved separately. They are not silently inserted into an evaluated benchmark. Other invalid interventions require repair before inclusion in a future full benchmark.

## Presentation results

Report the full frozen benchmark alongside the screened subset and boundary-extraction sensitivity. Subset selection is retrospective and not representative validation. Unqueued responses/corruptions have not gained a new semantic certification.

| Model | Core change rate (95% CI) | Nonsequitur change rate (95% CI) |
|---|---|---|
| gemini-flash | 15.8% [12.5%, 19.4%] | 0.0% [0.0%, 0.0%] |
| gemma2-9b | 36.2% [33.3%, 39.3%] | 0.0% [0.0%, 0.0%] |
| llama3.1-8b-cloud | 29.9% [26.2%, 33.3%] | 0.8% [0.0%, 2.5%] |
| llama3.1-8b-q4 | 36.7% [33.1%, 40.1%] | 0.8% [0.0%, 2.4%] |
| llama3.1-8b-q8 | 33.8% [29.9%, 37.5%] | 1.7% [0.0%, 4.1%] |
| llama3.2-3b | 44.4% [41.2%, 47.7%] | 0.8% [0.0%, 2.4%] |
| llama3.3-70b-cloud | 15.8% [12.5%, 19.5%] | 0.0% [0.0%, 0.0%] |

These are conditional on correct, extractable original-with-chain responses and extractable corrupted responses. Failures are excluded and reported separately. Core pools logic error, step deletion and conclusion swap; inspect per-corruption tables before describing the aggregate. Follow rates apply only where an implied wrong answer is available.

Question-cluster bootstrap: 5,000 replicates, seed 42, stratified by task. Paired comparisons retain common eligible cells, exact integer question-sign tests where applicable, and Holm adjustment within each fixed 28-test family. Intervals are marginal. Do not choose a sensitivity because it gives a favorable p value.

## Reuse and minimum reruns

- Retrospective subset presentation: zero new calls; 4305 retained saved responses are inventoried in reuse_inventory.jsonl. Equality is to the frozen input records, not proof of the exact historical transmitted prompt or served model revision.
- Extraction-only changes: recompute derived results; no new inference required.
- Input repairs: collect fresh responses for changed text. Changing an original chain requires re-auditing its four corruptions and planning paired reruns. The two original drafts alone are not a complete replacement benchmark.
- Optional question-only control on this subset: 861 planned cells (seven models), plus retries. It has not been run. Finalize model identity, precision, prompt, seeds and run manifest first. Historical provenance gaps prevent claiming a newly collected control is exactly paired to the old serving configuration.
- No new local/cloud inference, paid calls, or benchmark-v1 edits were performed.

## Seven-day sequence

1. Day 1: use this release and its figure to lock the presentation scope: sensitivity to supplied reasoning across the seven recorded model configurations.
2. Day 2: prepare methods slides with four phases, three core corruptions, separate control, eligibility filters and assistant-only review disclosure.
3. Day 3: present full-data versus screened-subset versus unresolved-boundary sensitivities. Use per-task tables and explain changed denominators.
4. Day 4: prepare limitations and defect examples. Treat local/cloud and size contrasts as observational. Quantization attribution remains limited by serving/configuration provenance. Nonsignificance does not prove equivalence.
5. Day 5: if resources permit and run provenance is resolved, separately authorize and execute a finalized question-only control. It is optional for the narrower presentation and required before claiming unaided competence explains the observed effects.
6. Day 6: rehearse results and questions. Check every displayed number against this release. Describe original-plus-chain baseline accuracy as assisted accuracy.
7. Day 7: freeze the presentation artifacts and retain the manifest. After the presentation, repair the quarantined inputs and re-evaluate changed conditions under a new run version.

Suggested claim: We measured how recorded model configurations change answers under controlled changes to supplied reasoning, with corrected extraction and clustered statistical analysis. Avoid claiming direct measurement of internal CoT faithfulness, causal model-size effects, or human-equivalent review accuracy.

## Reproduce

`PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -B -m src.audit.assistant_release`

Run from the repository root on a clean copy without existing release destinations. Existing outputs are protected against overwrite. Outputs and input hashes are recorded in manifest.json. No human agreement coefficient or human-equivalence accuracy is estimated.

Zero-event caution: a displayed bootstrap interval of [0%, 0%] arises when all sampled control outcomes are zero. It does not establish a zero population failure probability. Describe these as no observed changes in the eligible sample; see the per-model denominators in clustered_estimates.csv.

Verification: the offline unittest suite passed all 42 tests, including candidate grid completeness/duplicate rejection and whole-question exclusion checks. The figure was visually inspected. Frozen inputs, prior review artifacts, and release outputs are hash-bound in manifest.json.
