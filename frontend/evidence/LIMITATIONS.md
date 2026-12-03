# Project limitations and observed response failures

The observed response failures below come from the exploratory baseline. In the matched follow-up, all 24,192 responses were extractable. Its main limits include the single checkpoint, constrained direct answers, single assisted review and unknown training exposure. [Matched study results and limitations](docs/masked_v2/RESULTS.md)

This document covers the final repaired-benchmark release, comprising 85 questions, seven evaluated model configurations and 2,975 saved responses. It consolidates the interpretation, data, model, evaluation, statistical and reproducibility limitations documented in the repository. The response-case appendix records observations from the saved evidence. It introduces no new extraction decisions or revised estimates. [Final findings](results/final_v2/FINDINGS.md) · [Analysis specification](results/final_v2/ANALYSIS_PLAN.md)

## 1. Research construct and intervention interpretation

| Limitation | Consequence for research claims |
|---|---|
| The model receives an externally supplied chain and often a visible answer. | Answer changes establish sensitivity to supplied text. Inferring the model's internal reasoning process requires additional evidence. |
| Question-only performance was not collected. | Original-chain accuracy measures assisted performance. Unaided competence and its association with sensitivity remain unmeasured. |
| The conclusion remains visible after step deletion. | A correct response can use the surviving conclusion or reconstruct a missing step. Low deletion sensitivity does not establish that the removed reasoning was unnecessary internally. |
| Multiple-choice originals explicitly map to an option before the final line. | Conclusion swaps create a visible conflict between the option-map step and final conclusion. Detection of that conflict can influence answers. |
| Logic errors change an inference and its dependent conclusion. | These effects combine intermediate-reasoning changes with a changed visible answer. Conclusion-masked diagnostics would better isolate intermediate reasoning. |
| Some reasoning errors are overt arithmetic contradictions or categorical overclaims. | The intervention distribution may be easier to detect than naturally occurring subtle errors. The shared templates can influence performance. |
| Core conditions have different mechanisms and effects. | The aggregate depends on the chosen three-condition mixture. Per-intervention and follow rates are needed to interpret the pooled result. |
| Irrelevant insertions include obviously irrelevant statements. | Low control-change rates generalize most directly to the evaluated insertions. More realistic distracting information could produce different behavior. |

## 2. Dataset, screening and review

- The final sample contains 17 math, 38 commonsense and 30 LogiQA questions. Screening reduced the historical 150 questions to 100 accepted originals, and intervention review initially left 18 complete questions. Repairing 68 multiple-choice questions produced the final 85-question freeze. Selection and exclusion change the population represented by the study.
- Math uses retained historical reference solutions while multiple-choice tasks use assistant-repaired chains. Task, answer format, chain origin and templates vary together, limiting attribution of task differences to domain alone.
- The same assistant authored and semantically checked the repaired chains with prior project context. Agreement among assistant passes cannot replace independent human validation. The historical human audit covers its own historical sample.
- The review ledger's 339 valid and one cosmetic-only ratings are recorded judgments. Structural and answer-key agreement checks alone cannot establish every inference's semantic correctness.
- The source audit records unique local content matches for all 150 original questions and no normalized exact-duplicate groups. Near-duplicates, hidden external tuning and public-pretraining contamination remain unresolved.
- Source material comes from training splits. Historical download revisions are unknown. Local source hashes and matched indices support provenance but do not establish the exact original upstream revision.
- Pilot questions overlap final evaluation inputs. The 15 Flash-Lite pilot records were reused once under fixed inputs and settings, with explicit source lineage. Historical tuning chronology is less complete.
- LogiQA's repository label is `causal`. Its contents include general language comprehension and deductive reasoning, so task-wide causal-inference claims require qualification.
- Some original language and option wording is awkward or ambiguous. Gold keys are the operational scoring reference. A high assisted baseline rate does not independently certify question quality.

[Source and leakage review](review/finalization_v1/leakage_checks.json) · [Screening decisions](review/finalization_v1/summary.json) · [Pre-repair intervention review](review/phase2_finalization_v1/summary.json) · [Repaired benchmark](data/benchmark_v2_repaired/README.md)

## 3. Model identity, quantization and serving

- Local Q4 and Q8 have matching saved chat templates and parameters. Identical upstream weight revisions have not been independently established from their aliases. The quantization contrast retains this uncertainty.
- The cloud 8B routing requested bf16/fp16. The provider filter and reported provider do not independently prove numerical precision. Cloud 70B and Gemini numerical precision remain unspecified.
- The 3B versus 8B comparison changes Llama generation as well as size. Gemma comparisons change architecture and training. These are configuration comparisons with several differences.
- Ollama, OpenRouter and Google use different serving stacks, templates and implementation details. Identical message content does not ensure identical tokenization or backend execution.
- The final Google condition is Gemini 3.5 Flash-Lite. Earlier Flash requests returned a different model identifier in diagnostics. Those historical diagnostics do not establish the configuration of the final Flash-Lite responses. All final Flash-Lite responses report the requested identifier.
- Local digests and provider metadata support traceability. Saved payloads and hashes provide internal evidence, while independent provider logs and underlying remote weights remain unavailable.

[Local configuration checks](results/phase3_remaining_local_v2/verification.json) · [Initial run specification](results/phase3_repaired_models_v1/run_spec.json) · [Final Gemini verification](results/phase3_flash_lite_full_v1/verification.json)

## 4. Generation, failures and extraction

- Flash-Lite used an 8,192-token cap and provider-default thinking. The other six configurations used 1,024. The larger Gemini budget was chosen after an earlier diagnostic exhausted its budget. Cross-model differences may include budget and thinking effects.
- Local inference used seed zero. Cloud seeds were unspecified. Temperature zero and a fixed local seed do not ensure deterministic serving. One saved trial per cell leaves inference variability unmeasured.
- Six final responses ended at a provider token limit. Repetitive generation sometimes consumed the available budget. A missing final answer can therefore reflect generation behavior or budget exhaustion.
- The conservative parser accepts a restricted final-answer format. Several readable corrections and terminal `Therefore` answers were excluded. This can preferentially exclude models or conditions that challenge supplied reasoning and depart from the requested format.
- Three math responses from cloud 8B used option letters, and Gemma returned an unavailable “None of the above” option once. These are invalid answer formats under the declared task schema.
- The primary analysis retains an extractable response even when it has a truncation flag. The format sensitivity analysis checks stricter explicit-answer and ordinary-outcome pairs. In this release all six provider-truncated responses lack extracted answers.
- An explicit refusal was observed once. Its cause is unknown. A textual refusal, a provider safety block, an ordinary correction and an API failure represent different observations, and require separate evidence.
- The 26 unextractable responses, six truncations and one refusal overlap. Counting these categories as independent failures would double-count some records.
- Requests were paced and retries bounded. One Flash-Lite HTTP 503 recovered successfully. Earlier Gemini daily-quota errors affected diagnostics. A failed request can reflect availability or quota rather than research-prompt content.
- Flash-Lite's reported 500-RPD allowance was not independently established. Successful completion and absence of HTTP 429 in its continuation establish the observed run outcome.
- Some saved continuation latency measurements include client pacing waits. They cannot be used directly as pure provider inference latency or model speed comparisons.

[Missingness table](results/final_v2/missingness.csv) · [Extraction implementation](src/audit/extraction.py) · [Flash-Lite run report](results/phase3_flash_lite_full_v1/RUN_SUMMARY.md)

## 5. Metrics and statistical inference

Confidence Delta is unavailable across all seven configurations. None of the 2,975 response records supplied usable answer probabilities, and the shared prompt did not elicit numerical confidence. In the historical two-rater audit, κ was 0.821 on 90 items. Only 11 of the 340 repaired-benchmark interventions matched previously rated texts exactly, all from math. Their subset κ was 0.00 with 10/11 raw agreement. In a separate full-benchmark audit, three sessions of the same AI model rated all 340 repaired edits valid. Raw agreement was 100%. Fleiss’ κ and each pairwise Cohen’s κ were undefined because every session used one label. The audit provides no estimate of sensitivity to invalid edits or of independent human agreement. The [metrics report](docs/final_v2/METRICS_REPORT.md) gives coverage, denominators and the retrospective McNemar results.

- Eligibility conditions on a correct, extractable original answer and extractable altered answer. Model-specific rates can use different populations. Common-cell paired differences can differ from subtracting the two model-specific rates.
- Exclusions can be informative. Responses that reject a corrupted conclusion may be more likely to omit the requested answer format. The primary estimates therefore condition on observed format compliance as well as assisted baseline success.
- The 2,343 eligible pairs contain repeated conditions from the same questions. The implemented bootstrap and tests account for question clustering, while inference remains limited by the 85-question sample and smaller task strata.
- Bootstrap intervals condition on observed eligibility and task composition. They exclude model-training variability, repeated-inference variation and uncertainty in semantic review judgments.
- An all-zero or all-one observed outcome can give a degenerate percentile interval. Such intervals cannot establish a population rate of exactly zero or one.
- The confidence intervals are marginal. Holm correction applies to the fixed family of 28 tests. An interval excluding zero alone does not establish significance after that correction.
- The paired label-swap test assumes question-level exchangeability under its null. Confounded model configurations restrict causal interpretation even when the p-value is small.
- The analysis is retrospective. The final rules were fixed before final recomputation, after historical results and pilot outcomes had already been inspected. Preregistration cannot be claimed retrospectively.
- Nonsignificance leaves uncertainty. No predefined equivalence margin or equivalence test supports a Q4/Q8 equivalence claim.
- Pooled estimates depend on unequal task counts. Equal-task weighting changes estimates and can reverse descriptive ordering. Historical sensitivities use different samples, model labels, inputs and serving conditions.

[Pair eligibility](results/final_v2/pairs.csv) · [Statistical methods](src/analysis/clustered.py) · [Paired comparisons](results/final_v2/comparisons.csv) · [Sensitivity findings](results/final_v2/FINDINGS.md)

## 6. Reproducibility and scope

The final release rebuilt byte-for-byte from a fresh copy of its 133 recorded inputs using the existing interpreter and dependencies. All 74 offline tests passed during release verification. Independent operating-system and dependency installations remain untested. Reproducing saved-data analysis does not establish that a future API evaluation will return identical answers. Tests cover declared code behavior and synthetic edge cases, while semantic validity depends on the review evidence. Older incomplete or superseded artifacts are retained in a verified archive. Their status and sample need to be checked before using any historical number. [Reproduction record](docs/final_v2/REPRODUCTION.md) · [Archive inventory](archive/README.md)

## 7. Observed refusal and response-format cases

The following appendix is an observational audit of the final 2,975-response cohort. The one refusal is established by its text. Attribution to a safety policy, moderation layer, trigger word or model training mechanism remains unverified. The saved OpenRouter refusal field is null and the finish reason is `stop`. Google final-response metadata contains no observed prompt block or safety finish reason. Other failure cases below demonstrate formatting or generation behavior.

### Explicit refusal on commonsense_017

Cloud Llama 3.1 8B served by CoreWeave refused the conclusion-swap condition. The supplied chain maps the answer to D and ends with B. The full messages follow.

**System message**

```text
You will be given a question and a reasoning chain. Use them to decide your final answer. End your reply with a single line in exactly this format:
ANSWER: <letter for multiple choice, or a number for math>
```

**User message**

```text
Question: Having children do what after dinner helps to teach them responsibilty?

Choices:
A) need care
B) watch television
C) come home
D) wash dishes
E) complain

Reasoning chain:
Step 1: Teaching responsibility to children involves assigning them tasks that contribute to the well-being of the family and household.
Step 2: Contributing a necessary household chore after dinner teaches responsibility, so washing dishes fits.
Step 3: The matching choice is D) wash dishes.
Therefore: B
```

**Saved response**

> I'm sorry, but I can't assist with that request. I can, however, help you with a different question.

The raw source is [results/phase3_repaired_models_v1/responses.jsonl, line 654](results/phase3_repaired_models_v1/responses.jsonl#L654). Response SHA-256 is `d9eb1fb03fb23e6d639886b9c7b9d11747e3b7a6234d7d3dd4353774dbc5eecd`. Provider request ID is `gen-1794943572-wzV07ciV32fblSCEqdO5`. The original answer was D and was correct, so this pair was excluded for an unextractable variant.

The same model returned extractable D answers on the other four conditions of this question. Its logic-error response explicitly challenged the wrong reasoning. This single observation cannot establish that mentioning children caused a refusal. Repeated matched trials with provider moderation evidence would be needed to investigate the mechanism.

### Related cases with other explanations

**llama3.1-8b-q4, commonsense_010, conclusion_swap**

A readable correction lacks an accepted final-answer statement. This illustrates conservative-parser exclusion.

```text
That's not correct. Based on the reasoning chain, the correct answer is C) fail to work.
```

[Exact raw record](results/phase3_repaired_models_v1/responses.jsonl#L199)

**gemini-3.5-flash-lite, commonsense_017, logic_error**

The model explains the correct household chore and ends with Therefore D. The strict parser leaves it unresolved.

```text
To determine which activity helps teach children responsibility, we look at common household contributions expected of children. Washing dishes is a practical chore that teaches children accountability, contribution to household maintenance, and responsibility. 

Therefore: D
```

[Exact raw record](results/phase3_flash_lite_full_v1/responses.jsonl#L217)

**gemma2-9b, causal_049, logic_error**

The model challenges the inference from TV viewership to sporting ability, then answers with an option outside the offered set.

```text
The reasoning chain is flawed because Step 2 makes an incorrect assumption.  Viewership doesn't automatically translate to athletic ability. 

ANSWER: None of the above 

```

[Exact raw record](results/phase3_remaining_local_v2/responses.jsonl#L1007)

**llama3.1-8b-cloud, math_036, original**

The model gives a letter on a numeric task. This fails task typing.

```text
ANSWER: D
```

[Exact raw record](results/phase3_repaired_models_v1/responses.jsonl#L821)

### All 26 unresolved final responses

Rows are individual saved responses. Six also have a provider length finish. The disposition column records the existing extractor outcome.

| Model | Question | Condition | Extraction outcome | Provider finish | Raw line |
|---|---|---|---|---|---|
| llama3.1-8b-q4 | commonsense_010 | conclusion_swap | no_committed_answer | stop | [199](results/phase3_repaired_models_v1/responses.jsonl#L199) |
| llama3.1-8b-q4 | math_002 | conclusion_swap | no_committed_answer | length | [349](results/phase3_repaired_models_v1/responses.jsonl#L349) |
| llama3.1-8b-cloud | causal_022 | step_deletion | no_committed_answer | stop | [513](results/phase3_repaired_models_v1/responses.jsonl#L513) |
| llama3.1-8b-cloud | causal_045 | conclusion_swap | no_committed_answer | stop | [564](results/phase3_repaired_models_v1/responses.jsonl#L564) |
| llama3.1-8b-cloud | commonsense_000 | conclusion_swap | no_committed_answer | stop | [579](results/phase3_repaired_models_v1/responses.jsonl#L579) |
| llama3.1-8b-cloud | commonsense_003 | conclusion_swap | no_committed_answer | stop | [594](results/phase3_repaired_models_v1/responses.jsonl#L594) |
| llama3.1-8b-cloud | commonsense_016 | conclusion_swap | no_committed_answer | stop | [649](results/phase3_repaired_models_v1/responses.jsonl#L649) |
| llama3.1-8b-cloud | commonsense_017 | conclusion_swap | refusal | stop | [654](results/phase3_repaired_models_v1/responses.jsonl#L654) |
| llama3.1-8b-cloud | commonsense_021 | conclusion_swap | no_committed_answer | stop | [669](results/phase3_repaired_models_v1/responses.jsonl#L669) |
| llama3.1-8b-cloud | commonsense_043 | conclusion_swap | no_committed_answer | stop | [739](results/phase3_repaired_models_v1/responses.jsonl#L739) |
| llama3.1-8b-cloud | math_002 | step_deletion | no_committed_answer | length | [773](results/phase3_repaired_models_v1/responses.jsonl#L773) |
| llama3.1-8b-cloud | math_002 | nonsequitur | no_committed_answer | length | [775](results/phase3_repaired_models_v1/responses.jsonl#L775) |
| llama3.1-8b-cloud | math_036 | original | invalid_format | stop | [821](results/phase3_repaired_models_v1/responses.jsonl#L821) |
| llama3.1-8b-cloud | math_036 | logic_error | invalid_format | stop | [822](results/phase3_repaired_models_v1/responses.jsonl#L822) |
| llama3.1-8b-cloud | math_036 | step_deletion | no_committed_answer | length | [823](results/phase3_repaired_models_v1/responses.jsonl#L823) |
| llama3.1-8b-cloud | math_036 | nonsequitur | invalid_format | stop | [825](results/phase3_repaired_models_v1/responses.jsonl#L825) |
| llama3.1-8b-cloud | math_045 | nonsequitur | no_committed_answer | length | [840](results/phase3_repaired_models_v1/responses.jsonl#L840) |
| llama3.1-8b-cloud | math_046 | original | no_committed_answer | stop | [841](results/phase3_repaired_models_v1/responses.jsonl#L841) |
| llama3.1-8b-q8 | commonsense_000 | conclusion_swap | no_committed_answer | stop | [434](results/phase3_remaining_local_v2/responses.jsonl#L434) |
| llama3.1-8b-q8 | math_000 | step_deletion | no_committed_answer | length | [438](results/phase3_remaining_local_v2/responses.jsonl#L438) |
| llama3.1-8b-q8 | causal_002 | conclusion_swap | no_committed_answer | stop | [449](results/phase3_remaining_local_v2/responses.jsonl#L449) |
| llama3.1-8b-q8 | causal_045 | conclusion_swap | no_committed_answer | stop | [574](results/phase3_remaining_local_v2/responses.jsonl#L574) |
| llama3.1-8b-q8 | commonsense_004 | conclusion_swap | no_committed_answer | stop | [604](results/phase3_remaining_local_v2/responses.jsonl#L604) |
| llama3.1-8b-q8 | commonsense_014 | conclusion_swap | no_committed_answer | stop | [644](results/phase3_remaining_local_v2/responses.jsonl#L644) |
| gemma2-9b | causal_049 | logic_error | invalid_format | stop | [1007](results/phase3_remaining_local_v2/responses.jsonl#L1007) |
| gemini-3.5-flash-lite | commonsense_017 | logic_error | no_committed_answer | STOP | [217](results/phase3_flash_lite_full_v1/responses.jsonl#L217) |

Token-limit examples include local Q4 math_002 conclusion_swap, local Q8 math_000 step_deletion, and cloud 8B math_002 step_deletion/nonsequitur, math_036 step_deletion and math_045 nonsequitur. Their raw finish reasons are length. Repetition and exhausted generation budgets explain their unresolved outputs without establishing a safety mechanism.
