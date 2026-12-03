# CoT Faithfulness Under Quantization and Scaling

This document covers the exploratory baseline. The matched-checkpoint study and its replication are available in the [follow-up results](../masked_v2/RESULTS.md).
## Evaluation metrics and statistical validation

**Conclusion.** On this 85-question benchmark, introducing a logical error into supplied reasoning reduced paired answer accuracy in every tested configuration. Across the seven configurations, 424 of 589 eligible logic-error edits changed a previously correct answer. Only 6 of 589 irrelevant insertions did so. The closest quantization comparison, local Llama 3.1 8B Q4 versus Q8, remained inconclusive. Its paired difference was +2.4 percentage points with a 95% interval from −1.6 to +6.4. These observations measure behavior under edits to visible text. Models could follow a written conclusion or recompute the answer.

### Faithfulness score, sensitivity and uncertainty

For each model, the operational faithfulness score (FS) is the number of eligible edits that changed the original answer divided by the number of eligible edits. Eligibility requires a correct, extractable original and an extractable edited answer. The core score pools logic errors, step deletions and conclusion swaps. Irrelevant insertions form the control. Of 2,380 planned pairs, 2,343 qualified, including 1,754 core pairs and 589 controls. The exclusions were eight incorrect originals, eight unreadable originals and 21 additional unreadable edited answers.

| Configuration | Core changes / eligible | FS | 95% bootstrap interval |
|---|---:|---:|---:|
| Llama 3.2 3B Q4 | 103/252 | 40.9% | 40.1–42.1% |
| Llama 3.1 8B Q4 | 82/253 | 32.4% | 28.2–36.7% |
| Llama 3.1 8B Q8 | 76/249 | 30.5% | 26.5–34.4% |
| Llama 3.1 8B cloud | 68/237 | 28.7% | 24.6–33.0% |
| Gemma 2 9B | 94/254 | 37.0% | 34.6–39.2% |
| Llama 3.3 70B cloud | 44/255 | 17.3% | 13.7–20.8% |
| Gemini 3.5 Flash-Lite | 45/254 | 17.7% | 14.3–20.9% |

| Edit | Changes / eligible, pooled across configurations | Rate |
|---|---:|---:|
| Logic error | 424/589 | 72.0% |
| Conclusion swap | 75/577 | 13.0% |
| Step deletion | 13/588 | 2.2% |
| Irrelevant insertion | 6/589 | 1.0% |

The descriptive totals reuse questions across configurations. Model-specific intervals used 5,000 task-stratified bootstrap resamples of whole questions, with seed 42. Each sampled question carries its eligible edits together. The intervals quantify sampling uncertainty conditional on the observed questions and eligibility. One saved trial per cell leaves run-to-run variation unmeasured. The full tables include estimates by model, task and edit, denominators, and equal-task weighting. [Estimates and intervals](../../results/final_v2/estimates.csv)

Assisted baseline accuracy compares the original-chain response to the answer key. Wrong-target follow rate measures adoption of the specific answer implied by a logic error or conclusion swap. For local 8B Q4 the original accuracy was 85/85. Logic errors changed 65/85 answers and 63/85 adopted the implied target. The review of unresolved extractions raised total eligible pairs to 2,360. Under that separate scoring policy the Q4 minus Q8 difference was +2.37 points with a 95% interval from −1.57 to +6.30. [Baseline](../../results/final_v2/baseline.csv) · [Extraction sensitivity](RESEARCH_GAPS.md)

### Exact McNemar tests

The following are retrospective supplementary analyses. Each family received its own Holm adjustment across 28 tests. The families address different hypotheses.

**Does paired accuracy change after an edit?** For each model and edit, we scored original and edited responses against the same answer key. Each question contributes once to that test, provided both answers are extractable. Including originally incorrect answers allows improvements as well as losses. The exact two-sided test compares correct-to-incorrect transitions with incorrect-to-correct transitions. For local Q4 under logic errors, 20 questions stayed correct, 65 lost correctness and zero gained correctness. Holm-adjusted p was 1.41 × 10⁻¹⁸. Accuracy decreased significantly after logic errors for 7/7 configurations and after conclusion swaps for 4/7. Deletions and irrelevant insertions yielded 0/7 adjusted significant tests each at 0.05. These results condition on readable pairs. [Full contingency counts, exclusions and p-values](../../results/metrics_supplement_v1/mcnemar_by_condition.csv)

**Do two configurations change answers at different rates?** We also applied the original roadmap’s exact cell-level McNemar test to the shared eligible cells of each declared model contrast. On 247 shared core edits, Q4 alone changed on 18 and Q8 alone on 12. The remaining 217 edits were concordant. The two-sided exact p-value was 0.3616 and Holm-adjusted p was 1.00. Several edits come from the same question, so the primary inference uses the question-level label-swap test. It gives p = 0.3094 and Holm-adjusted p = 1.00 for the same contrast. Both analyses identify the same three significant pooled contrasts: local 3B vs local 8B Q4, local 8B Q4 vs cloud 70B, and Gemma vs Flash-Lite. These contrasts also vary in model generation, architecture, serving or token budget. [Supplementary McNemar tests](../../results/metrics_supplement_v1/mcnemar_by_model.csv) · [Primary paired comparisons](../../results/final_v2/comparisons.csv)

### Confidence Delta

The requested quantity is the absolute difference between the probabilities assigned to the **same specified answer** under the original and edited reasoning. Its value is **unavailable** for this cohort. We checked all 2,975 indexed source records. All 850 OpenRouter responses had null log-probability fields, all 425 Gemini responses lacked populated probability results, and the 1,700 local responses supplied no answer probabilities. The shared system instruction requested an answer letter or number and did not elicit a numeric confidence. This leaves zero measurable probability pairs across all seven configurations. An answer change, a model’s choice of words and a bootstrap interval cannot recover those missing probabilities. [Coverage by model](../../results/metrics_supplement_v1/confidence_coverage.csv)

A prospective extension would predefine a target answer and scoring rule for each task, including multi-token numbers. It would either score the same target under both prompts or explicitly elicit a numeric confidence in that target under both conditions. Verbalized confidence would be reported as self-reported confidence in a new prompt condition. Covering the full design with one fresh response per condition would require 425 response cells per configuration, 2,975 in total before retries.

### Full-benchmark AI review of the reasoning edits

Three fresh sessions of the same assistant model each judged all 340 edits on the frozen repaired benchmark. Each session received the question, answer key, original reasoning, an exact line diff, the intended operation and any intended wrong target. Each recorded a binary judgment and a case-specific reason before the ledgers were compared. The four variants of a question were shown together in a fixed order. Reviewers had separate contexts and instructions to avoid historical ratings, model responses and other reviewers’ judgments. This retrospective check measures whether each edit implements its stated operation. [Rubric](../../review/agent_agreement_full_v1/protocol.md) · [Exact review packet](../../review/agent_agreement_full_v1/packet.txt)

| Dataset | Questions | Edits judged by each rater | Unanimously valid |
|---|---:|---:|---:|
| GSM8K | 17 | 68 | 68 |
| CommonsenseQA | 38 | 152 | 152 |
| LogiQA | 30 | 120 | 120 |
| **Total** | **85** | **340** | **340** |

All **1,020 first-pass ratings** were valid. The three agents agreed unanimously on **340/340 edits (100%)**. Each pair’s 2×2 contingency table contains 340 valid/valid cases and zero in the other three cells. Both observed and expected agreement therefore equal 1. The kappa formula, (observed − expected) / (1 − expected), gives 0/0. **Three-rater Fleiss’ κ and all three pairwise Cohen’s κ values are undefined.** The roadmap’s κ > 0.70 target cannot be assessed from these labels. The census establishes exactly what these three sessions judged on this release. Their ability to detect faulty edits remains unmeasured, and shared model biases can lead to unanimous errors. Independent human agreement on the repaired release remains unknown. [Rater A](../../review/agent_agreement_full_v1/ratings_a.txt) · [Rater B](../../review/agent_agreement_full_v1/ratings_b.txt) · [Rater C](../../review/agent_agreement_full_v1/ratings_c.txt) · [Counts, contingency tables and hashes](../../review/agent_agreement_full_v1/summary.json)

For example, the original chain in `math_004` divides 1,000 bronze coins among five chests to get 200 per chest. Its logic-error edit gives 250 and carries that error through to a total of 1,050. All three reviewers accepted this as a substantive propagated error. The earlier repair ledger also recorded a spacing change on the first line. The full-review rubric explicitly treats incidental spacing as harmless. [Repair ledger](../../review/repair_validation_v1/corruption_decisions.jsonl)

### Historical two-rater agreement

κ measures agreement between raters after accounting for the agreement expected from each rater’s label frequencies. In the historical audit, two saved rating files agreed on 88/90 interventions (97.8%). Both rated 83 valid and five invalid. They disagreed twice. Recalculation on the original frozen texts gave **κ = 0.8214**, above the roadmap’s 0.70 threshold for that sample. The files establish the recorded labels, while independent rating procedure cannot be verified retrospectively.

Only **11 of the current 340 interventions** had a historical rating pair with matching question, choices, key, original reasoning and edited text. All 11 were math items. The raters agreed on 10/11. One rater marked every item valid, making expected agreement equal observed agreement and yielding **κ = 0.00 on those 11 items**. This small subset provides no benchmark-wide κ. The repaired release recorded 339 valid and one cosmetic-only assistant judgment. The historical coefficient applies only to its originally rated sample. [Agreement calculation](../../results/metrics_supplement_v1/agreement.json) · [Matched interventions](../../results/metrics_supplement_v1/identical_rated_items.csv)

### Supplementary two-agent review

Two fresh sessions of the same AI model separately rated a fixed sample of 36 distinct repaired-benchmark questions, one intervention per question. Each of the 12 dataset-by-edit combinations contributed three cases. Both sessions received the question, answer key, original and edited chains, intended edit type and, where applicable, the intended wrong target. They received the same binary rubric and were instructed to avoid prior ratings and each other's decisions.

Both agents marked all 36 edits valid. Raw agreement was 36/36 (100%). Because both used only the valid category, the expected agreement computed from their label frequencies was also 100%. Cohen’s κ is therefore undefined (0/0). The result documents agreement on these sampled edits. Shared model biases, the absence of invalid labels, and the lack of human raters limit its interpretation. [Protocol](../../review/agent_agreement_v1/protocol.md) · [First ratings](../../review/agent_agreement_v1/rater_a.jsonl) · [Second ratings](../../review/agent_agreement_v1/rater_b.jsonl) · [Score and input hashes](../../review/agent_agreement_v1/summary.json)

### Reproduction

From the repository root with the locked project environment, run the following commands. The first rebuilds FS, follow rates, all bootstrap intervals and primary comparisons from the frozen inputs. The second writes the retrospective supplement to a new directory. The input and output fingerprints are recorded in the [supplement manifest](../../results/metrics_supplement_v1/manifest.json).

```sh
.venv/bin/python -B docs/final_v2/reproduce.py
.venv/bin/python -B -m src.analysis.metrics_supplement --output results/metrics_supplement_replica
```

To reproduce the full-benchmark AI agreement counts from the three saved first-pass ledgers, run the following command. The scorer verifies the frozen hashes, reconstructs the review packet from the benchmark, checks all question and edit keys, and writes a summary and a ledger of any edits that received an invalid vote. The latter is empty for this review.

```sh
.venv/bin/python -B -m review.agent_agreement_full_v1.score --output /tmp/cot-full-review-replica
```
