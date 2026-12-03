# Retrospective Phase 2 and corrected analysis plan

Prepared 5 November 2026 before calculating this version's new intervals/tests.
The original results have already been inspected; this is a retrospective plan,
not preregistration. It does not authorize model calls or benchmark regeneration.

## Populations and sensitivity policies

- Preserve the roadmap's baseline-correct and extractable-corrupted-answer filter.
- Retain the original three core corruptions; report nonsequitur separately.
- Analyze the four extraction modes from offline audit v1: historical,
  conservative, historical without layer 3, and conservative without layer 3.
  Conservative extraction is an automated sensitivity rule, not final adjudication.
- For each extraction mode, report the full frozen benchmark and a
  `flag_exclusion` sensitivity policy. The latter excludes all variants from the
  two originals marked `verified_defect` in the hash-bound Phase 1 ledger, and
  excludes individual corruption cells with any strict structural flag. It
  includes literal/cosmetic flags and is deliberately broader than a semantic
  invalidity determination. Do not call it a validated or clean benchmark.
- Potentially ambiguous original chains and unassessed semantic cases remain
  visible in the ledgers. They are not silently excluded.

## Estimates and uncertainty

- Primary summaries are means over eligible cells, conditional on the baseline
  filter. Also report equal-task-weighted descriptive means for all-task plots/tables.
- Resample whole `(task, question)` clusters within each task, retaining all
  included corruption cells. Use 5,000 replicates, seed 42, and percentile 95% CIs.
- Give both cell and question denominators. Zero eligible pairs is unestimable,
  not a zero rate. Follow-rate denominators include only cells with known implied
  answers, and their intervals use the same question-cluster procedure.

## Planned comparisons retained from ROADMAP.md

1. Llama 8B Q4 versus Q8.
2. Llama 8B Q4 versus cloud 8B.
3. Llama 8B Q8 versus cloud 8B.
4. Llama 3B versus local 8B Q4.
5. Local 8B Q4 versus cloud 70B.
6. Local 8B Q4 versus Gemma 9B.
7. Gemma 9B versus Gemini.

Each comparison is computed for all tasks pooled and for each of the three tasks,
on common eligible `(task, id, corruption)` core cells. Report A-minus-B effect
sizes and paired cluster-bootstrap CIs. These may differ from differences of
model-specific point estimates because the common eligible populations differ.

For a two-sided test, swap the A/B model labels for all common cells of a question
together. Compute the exact sign-sum distribution using integer dynamic programming
for the binary outcomes used here. For noninteger future outcomes, enumerate all
signs when at most 16 question contributions are nonzero; otherwise use 20,000
random swaps with seed 42 and the plus-one p-value correction.
This tests a question-level exchangeability null, not a causal precision-only
effect. No p-value can remove architecture, training, or serving confounds.

Implementation refinement: the first implementation used Monte Carlo for larger
comparisons. Near-threshold Monte Carlo p-values motivated the exact integer
calculation before finalizing this version. This changes numerical precision,
not the statistic, null, comparison family, or selected observations. Marginal
95% intervals are not simultaneous/multiplicity-adjusted intervals.

Apply Holm correction to the fixed family of 28 comparisons separately within
each extraction-mode/benchmark-policy analysis. The full-benchmark historical
analysis is the reference analysis; the others are explicitly sensitivity checks.
Do not select the most favorable significance across sensitivity families. No
equivalence margin or equivalence claim is introduced in this version.

## Figures and release

Plot matching estimates and CIs: model/task core heatmaps, per-corruption pooled
rates, paired quantization-comparison differences, and benchmark-policy sensitivity.
Use the corrected tabular statistics directly, without a plotting-library bootstrap.
Label extraction modes, common-pair differences, task stratification, and control.
Save PNG and SVG versions in a new versioned analysis directory. Keep historical
raw responses, frozen inputs, prior analyses, and prior publication figures intact.

An assistant ledger records the 27 literal structural flags with distinctions
between cosmetic edits, protocol departures, restored deleted content, and
punctuation artifacts. It is not an independent human adjudication. The saved
90-row human audit remains a passing historical sample under its original rule.
