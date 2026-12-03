# Addressing the three research gaps

This document covers the exploratory baseline. The matched-checkpoint study and its replication are available in the [follow-up results](../masked_v2/RESULTS.md).

## Extraction review completed offline

The assistant re-reviewed all 26 unresolved final-v2 responses under a saved-response policy, with prior project context disclosed. Fourteen responses contain unambiguous endorsed answers. Twelve remain unresolved, comprising six truncated outputs, one refusal, three math replies with invalid explicit letters, one unavailable multiple-choice option and one boundary option argument. Counting the boundary argument as D is an additional sensitivity.

Recovering the 14 commitments gives 2,360 eligible pairs, compared with 2,343 under strict extraction. Recovering an original answer can enable several downstream pairs, which explains the 17-pair increase. The boundary sensitivity gives 2,361. The full response and review decision are recorded in adjudication_ledger.csv with original hashes and source lines. The policy keeps explicit invalid task answers unresolved even when the explanation contains a number.

| Model | Strict core rate | Assistant-reviewed core rate |
|---|---:|---:|
| Llama 3B | 40.87% | 40.87% |
| Local Llama 8B Q4 | 32.41% | 32.28% |
| Local Llama 8B Q8 | 30.52% | 29.92% |
| Cloud Llama 8B | 28.69% | 27.64% |
| Gemma 9B | 37.01% | 37.01% |
| Cloud Llama 70B | 17.25% | 17.25% |
| Gemini Flash-Lite | 17.72% | 17.65% |

The three pooled model contrasts that survived Holm correction under strict extraction also survive the assistant-reviewed sensitivity. This review quantifies extraction dependence. Assistant judgments still carry review uncertainty. The original strict release remains the reference for the report, and the reviewed version is an additional sensitivity with its own manifest.

[Policy](../../review/extraction_v2/POLICY.md) · [Ledger](../../results/extraction_sensitivity_v2/adjudication_ledger.csv) · [Reviewed comparisons](../../results/extraction_sensitivity_v2/assistant_v2_comparisons.csv)

## Quantization uncertainty remains an empirical result

The reviewed Q4-minus-Q8 contrast is +2.37 percentage points on common eligible cells, with a 95% interval of −1.57 to +6.30 and Holm p = 1.00. Boundary-case inclusion gives the same quantization estimate. The strict estimate was +2.43, with interval −1.59 to +6.40. Format handling therefore does not resolve the uncertainty.

A further quantization study would define a scientifically meaningful effect or equivalence margin before choosing sample size, verify the same source-weight revision across quantizations, and expand the independently reviewed question sample. Repeated trials could separately estimate serving variability. Repeating the same 85 questions does not create additional independent benchmark questions. Required sample size needs an explicit target effect and power calculation that preserves question clustering and the declared comparison family.

The report can state the measured interval and uncertainty accurately. Statistical significance cannot be guaranteed by a rerun. Equivalence requires its own predefined margin and design.

## Configuration differences require controls or narrower attribution

The local Q4/Q8 comparison is the primary quantization contrast. Their chat templates and saved parameters match. Upstream weight equivalence remains unverified. Cloud versus local comparisons remain observational configuration contrasts. Cloud numerical precision is unspecified or requested through routing without independent verification.

Flash-Lite used 8192 output tokens and default thinking, while other models used 1024. A separately versioned Flash-Lite 1024-token experiment on the same benchmark would provide a matched-cap sensitivity. It requires a three-task pilot followed by the full 425-cell cohort, explicit source lineage and sufficient quota. Token-limit failures must be retained. Selecting only conditions that finish under the lower cap would introduce another selection effect. Equal caps do not make thinking policies, tokenizers, training or serving identical.

If a matched-cap pilot produces unacceptable censoring, the defensible alternatives are reporting that budget dependence or collecting a new common-budget cohort across the models. The latter expands the model-call budget materially. Neither option can establish historical cloud precision retrospectively.

These decisions require a scope choice before new evaluations. The completed offline analysis already supports a presentation with qualified configuration claims and an extraction sensitivity. A stronger causal quantization or budget-controlled study requires additional experiments and configuration evidence.
