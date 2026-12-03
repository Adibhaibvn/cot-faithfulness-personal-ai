# Corrected statistics and figures — review v2

Prepared 5 November 2026. This is a retrospective analysis with corrected statistical methods. Extraction and benchmark sensitivity results still await independent semantic adjudication.

## What changed

- Whole questions, with all their included corruption cells, are resampled within task strata for 95% percentile confidence intervals.
- Paired model differences use common eligible cells; the model labels are swapped for all cells of a question together in the test.
- Holm adjustment is applied to the fixed 28-test family separately for each declared analysis. Sensitivity families are not alternative opportunities to claim significance.
- Figure intervals come directly from the corresponding table statistic. No seaborn aggregate-row bootstrap is used.
- Bootstrap replicates: 5000; seed: 42. Integer question contributions use the full exact sign distribution via dynamic programming. Noninteger fallback: exact enumeration for up to 16 contributions, otherwise 20000 Monte Carlo draws with a plus-one correction.

- The 95% intervals are marginal, not multiplicity-adjusted. A marginal interval excluding zero does not automatically imply significance after Holm adjustment.

## Phase 2 validity audit

All 600 variants were checked; 27 have literal structural flags: {"logic_error": 14, "nonsequitur": 4, "step_deletion": 9}.
Flags include cosmetic edits and protocol departures as well as material defects. They are not an estimated semantic invalidity rate.
The full frozen benchmark is retained. `flag_exclusion` omits individual flagged corruptions and all cells from the two originals marked verified defects. It is deliberately broad sensitivity analysis, not a validated replacement benchmark.

## Eligible analysis populations

| Extraction | Benchmark policy | Core cells | Control cells | Questions with any valid core cell |
|---|---|---:|---:|---:|
| historical | full_benchmark | 3113 | 1038 | 150 |
| historical | flag_exclusion | 2927 | 1004 | 148 |
| conservative | full_benchmark | 3043 | 1026 | 150 |
| conservative | flag_exclusion | 2859 | 992 | 148 |
| historical_no_layer3 | full_benchmark | 3105 | 1037 | 150 |
| historical_no_layer3 | flag_exclusion | 2919 | 1003 | 148 |
| conservative_no_layer3 | full_benchmark | 3043 | 1026 | 150 |
| conservative_no_layer3 | flag_exclusion | 2859 | 992 | 148 |

Question counts in this table are distinct benchmark questions across models. Individual estimates and paired comparisons include their own question/cell denominators.
The conservative parser rejects ambiguous or unlabelled replies rather than guessing their last number. Its exclusions can also remove interpretable answers; it is not an authoritative re-extraction.

## Reference paired comparisons — full benchmark, stored extractions

Positive differences mean A changes more often than B on their common eligible core cells. Effects are conditional on both models' valid original answers; they are not differences between unrelated baseline populations.

| A | B | Paired cells | Questions | Difference | 95% CI | Holm p |
|---|---|---:|---:|---:|---|---:|
| llama3.1-8b-q4 | llama3.1-8b-q8 | 441 | 148 | 0.0317 | [-0.0045, 0.0700] | 1 |
| llama3.1-8b-q4 | llama3.1-8b-cloud | 439 | 147 | 0.0456 | [0.0091, 0.0818] | 0.262263 |
| llama3.1-8b-q8 | llama3.1-8b-cloud | 441 | 148 | 0.0181 | [-0.0159, 0.0523] | 1 |
| llama3.2-3b | llama3.1-8b-q4 | 444 | 148 | 0.0721 | [0.0338, 0.1104] | 0.0344732 |
| llama3.1-8b-q4 | llama3.3-70b-cloud | 440 | 148 | 0.2091 | [0.1689, 0.2489] | 7.83609e-16 |
| llama3.1-8b-q4 | gemma2-9b | 443 | 148 | 0.0045 | [-0.0316, 0.0408] | 1 |
| gemma2-9b | gemini-flash | 440 | 147 | 0.2182 | [0.1818, 0.2551] | 1.27739e-15 |

## Validity sensitivity of the all-task comparisons

These columns are separately declared sensitivity families, not opportunities to select the smallest p-value.

| A | B | Stored: full | Stored: flag exclusion | Conservative: full | Conservative: flag exclusion |
|---|---|---:|---:|---:|---:|
| llama3.1-8b-q4 | llama3.1-8b-q8 | 1 | 0.922199 | 1 | 1 |
| llama3.1-8b-q4 | llama3.1-8b-cloud | 0.262263 | 0.142092 | 0.210373 | 0.087383 |
| llama3.1-8b-q8 | llama3.1-8b-cloud | 1 | 1 | 1 | 1 |
| llama3.2-3b | llama3.1-8b-q4 | 0.0344732 | 0.0863308 | 0.0252647 | 0.057946 |
| llama3.1-8b-q4 | llama3.3-70b-cloud | 7.83609e-16 | 2.04407e-15 | 4.41014e-18 | 1.04201e-17 |
| llama3.1-8b-q4 | gemma2-9b | 1 | 1 | 1 | 1 |
| gemma2-9b | gemini-flash | 1.27739e-15 | 1.33154e-13 | 2.52009e-15 | 1.48301e-13 |

Entries are Holm-adjusted p-values. The 3B-versus-8B result changes significance under the declared sensitivity analyses; a general inverse-scaling claim therefore needs qualification. Exclusions also change the eligible population; exact integer tests eliminate permutation simulation noise.

## Interpretation and limits

The study measures answer sensitivity to supplied reasoning chains. Neither a correct answer with a supplied gold conclusion nor a short response establishes unaided competence or internal reasoning faithfulness.
A nonsignificant difference does not establish quantization equivalence. No equivalence margin/test is retroactively introduced here. Local Q4/Q8 comparisons and cloud comparisons retain different serving/training confounds.
Bootstrap intervals condition on observed baseline eligibility and missingness; they do not capture unmeasured repeated-run or model-training variability. At all-zero/all-one boundaries, the percentile bootstrap can be degenerate and cannot establish that the population rate is exactly zero or one. The permutation test uses a question-level exchangeability null.
Structural checks cannot certify a single plausible logical error, a load-bearing deletion, or an irrelevant insertion. The original 90-row human audit remains passing evidence for its sampled rows, and new assistant notes are not independent human ratings.
## Artifacts and reproduction

- `clustered_estimates.csv`: per-task and all-task rates, matched confidence intervals, denominators, and pooled/equal-task weighting.
- `paired_comparisons.csv` and `paired_cells.csv`: clustered differences, p-values, common-cell coverage, and row-level traceability.
- `validity_exclusions.csv`: every additional excluded eligible cell and its policy reason.
- `baseline_accuracy.csv` and `extraction_failures.csv`: the original-answer filter and extraction missingness before benchmark-policy sensitivity.
- `figures/`: four PNG/SVG figure pairs with matching statistics; main figures retain all frozen questions and contrast stored/conservative extractions.
- `analysis_manifest.json`: input/output hashes, code snapshots, inference settings, and package versions.

```bash
.venv/bin/python -B -m unittest discover -s tests -v
.venv/bin/python -B -m src.audit.phase2 --overwrite
.venv/bin/python -B -m src.analysis.reviewed --overwrite
```

Next: independently adjudicate the extraction and corruption queues, then decide whether a versioned corrected benchmark or new question-only control is needed. No model calls or benchmark modifications were made by these analyses.
