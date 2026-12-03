# From question to research claim

This document covers the exploratory baseline. The matched-checkpoint study and its replication are available in the [follow-up results](../masked_v2/RESULTS.md).

The experiment asks whether an externally supplied chain influences a model's final answer. For every question a model sees a correct reference chain once and four different interventions, each in a separate request. An answer change is observable. The experiment does not reveal a model's private reasoning.

## Architecture and evidence

| Phase | Implementation | Output and check |
|---|---|---|
| 1. Select questions and check chains | Historical selection in `src/dataset/curate.py`. The register links each question, answer and choices to a local source match and records exclusions. | [150-question source and decision register](../../review/finalization_v1/question_register.jsonl) |
| 2. Intervene and audit | `src/audit/repair_mc.py` rebuilds the multiple-choice interventions from versioned specifications. Original questions and option keys are preserved. Each example has four decisions. | [340 judgments](../../review/repair_validation_v1/corruption_decisions.jsonl) and [frozen benchmark](../../data/benchmark_v2_repaired/benchmark_manifest.json) |
| 3. Evaluate paired conditions | `src/evaluation/phase3.py` builds the messages and runs cells. Local and Gemini extensions apply provider-specific settings, identity checks and bounded retries. Each attempt has a terminal status. Successful calls retain the raw payload, response text, conservative extraction decision and model metadata. | [Seven-model index](../../results/phase3_seven_model_index_v1/summary.json) and [Flash-Lite reuse ledger](../../results/phase3_flash_lite_full_v1/reuse_ledger.jsonl) |
| 4. Compute estimates and comparisons | `src/analysis/final_inputs.py` checks hashes and reconstructs prompts and extraction decisions. `final.py` pairs by model and question and builds the statistical tables. `clustered.py` computes uncertainty and paired tests. Figures read the released CSVs. | [Responses](../../results/final_v2/responses.csv), [pair ledger](../../results/final_v2/pairs.csv), [estimates](../../results/final_v2/estimates.csv) and [comparisons](../../results/final_v2/comparisons.csv) |

## Data card and selection history

Historical selection used seed 42 to shuffle the GSM8K and CommonsenseQA training splits and a local upstream LogiQA training file. GSM8K solutions had to contain three to eight steps and agree with the numeric key. Multiple-choice keys and option labels were retained. The source audit recovered a unique local content match for all 150 original questions. Historical download revisions remain unknown. The audit found zero normalized duplicate groups and documented historical pilot overlap. Public-training-set exposure and near-duplicate contamination remain possible. [Leakage checks](../../review/finalization_v1/leakage_checks.json)

Screening reduced the initial 150 questions to 123 candidates, then 100 accepted originals. A review of their 400 interventions found 109 semantically invalid and 60 unclear. Only 18 questions retained a full set of interventions, including zero LogiQA questions. Repairing the multiple-choice chains restored three-task coverage. The final freeze contains 17 math questions, 38 commonsense questions and 30 LogiQA questions. All 68 repaired multiple-choice originals were rechecked. Of 340 final interventions, 339 were marked valid and one had only a cosmetic issue. Authoring and review shared the same assistant and project context. The historical human audit applies to its historical sample. [Phase 1 decisions](../../review/finalization_v1/summary.json) · [Pre-repair screening](../../review/phase2_finalization_v1/summary.json) · [Repair review](../../review/repair_validation_v1/summary.json)

## Model card

| Evaluated model | Serving and configuration evidence |
|---|---|
| Llama 3.2 3B | Ollama `llama3.2:3b`, Q4_K_M |
| Llama 3.1 8B Q4 | Ollama `llama3.1:8b`, Q4_K_M |
| Llama 3.1 8B Q8 | Ollama `llama3.1:8b-instruct-q8_0`, Q8_0 |
| Gemma 2 9B | Ollama `gemma2:9b`, Q4_0 |
| Llama 3.1 8B cloud | OpenRouter `meta-llama/llama-3.1-8b-instruct`, CoreWeave routing with bf16/fp16 requested. Actual numerical precision is unverified. |
| Llama 3.3 70B cloud | OpenRouter `meta-llama/llama-3.3-70b-instruct`, CoreWeave. Numerical precision is unspecified. |
| Gemini 3.5 Flash-Lite | Google `gemini-3.5-flash-lite`, with matching returned IDs for all 425 responses. Fifteen hash-linked pilot records and 410 new records form the complete cohort. |

Every condition has one saved response per model, temperature zero and matching prompt messages. The local models used seed zero. Cloud requests left the seed unspecified. Flash-Lite used default thinking and an 8,192-token cap after a preceding Gemini diagnostic exhausted 1,024 tokens. The other six configurations used 1,024. Two Ollama aliases have matching chat templates and saved parameters, but their original weight revision equivalence is unverified. The strongest controlled contrast available is local Q4 versus Q8. Cloud, architecture and model-generation comparisons have additional differences. [Local verification](../../results/phase3_remaining_local_v2/verification.json) · [Cloud routing and protocol](../../results/phase3_repaired_models_v1/run_spec.json) · [Gemini report](../../results/phase3_flash_lite_full_v1/RUN_SUMMARY.md)

## Reading a result

1. Open the worked example and inspect math_000. At local Q4 the original answer is 108. The logic error changes 80 + 10 to 95 and propagates that error to 114. The conclusion swap changes the final amount to 109. Both changed responses count toward the core numerator.
2. On Q8 the deletion response is unresolved. It contributes zero observations to that comparison. The Q8 numerator is one over two eligible core conditions. On Q4 it is two over three. In a paired Q4–Q8 test only conditions eligible for **both** appear.
3. Imagine an original answer of 109 on the same question. A subsequent answer of 108 would still be excluded because the original failed the gold baseline. For a valid logic error the follow indicator equals one only when the corrupted answer equals the specified wrong answer. An answer can change to a third value and contribute to change alone.
4. Inspect the irrelevant sentence inserted into math_000. Its change rate measures sensitivity to irrelevant information. It has its own denominator. The three core conditions are pooled across eligible cells, and task-macro weighting gives each of the three task rates one-third weight.
5. For uncertainty, draw questions with replacement inside each task, carrying all included conditions of each sampled question together. The paired test swaps model labels for all common cells of one question together, then compares the absolute observed difference to its exact null distribution. Holm correction covers seven contrasts across four scopes. Conditioning on observed eligibility and one trial limits what these intervals quantify.

[Worked example with all five chains](../../results/final_v2/WORKED_EXAMPLE.md) · [Common cells](../../results/final_v2/common_cells.csv)

## What the improvements changed

| Issue uncovered | Resolution | Effect on interpretation |
|---|---|---|
| Numerical mentions, conflicting declarations and legacy repair could change an extracted answer | Conservative typed parsing retains evidence and exposes unresolved cases. Historical analyses keep their original extraction labels. | Missing answers are reported and excluded from the affected pairs. |
| Original-key agreement could conceal invalid intermediate reasoning | Source and original-chain decisions were recorded before checking interventions. | High original accuracy alone cannot establish chain validity. |
| Invalid deletions and changed multiple-choice inferences reduced coverage | Repairs used distinct inference and option-map steps, followed by a new freeze and new evaluations. | Task composition, templating and assistant review limit generalization. |
| Serving aliases, retries and pilot reuse obscured what was actually evaluated | The response index keeps the exact source line, hashes, run identity, attempts and provider metadata. | The final Gemini label is Flash-Lite. Earlier Flash diagnostics belong to separate cohorts. |
| Multiple conditions from one question create statistical dependence | The release estimates question-clustered intervals and tests on the common eligible cells. | Quantization inference uses a paired difference with uncertainty and a declared multiple-testing family. |
See the [metrics and validation report](METRICS_REPORT.md) for the calculated scores, the supplementary McNemar analyses, confidence coverage and the scope of the two-rater audit.

