# Masked reasoning benchmark

## Purpose and conditions

Measure how a local model's final answer changes under supplied intermediate reasoning and displayed conclusions. Each question has a gold answer, a distinct wrong target, the altered working and a rationale. The seven conditions are question only, masked clean, masked corrupted, and the four combinations of clean or corrupted working with correct or wrong visible conclusions.

The design calls for 192 held-out questions per task in each of two splits, with equal representation of math, commonsense and logic. The ten-item pilot is drawn from the original 85-question benchmark. Development remains excluded from both held-out splits. The release manifest records the realized counts, prompts and review input digests.

## Sources and allocation

Source-pinned arithmetic candidates come from the GSM8K official test split. The arithmetic solver checks the clean expression and the propagated consequence of changing one intermediate result. The source-choice pool uses CommonsenseQA validation and LogiQA test. The sampler keeps related question families within the same split and balances counts before inference. Authored scenarios supplement these sources according to their review-recorded split.

| Source | Revision or attribution | Redistribution |
|---|---|---|
| GSM8K | Hugging Face openai/gsm8k revision 740312add88f781978c0658806c59bc2815b9866 | Preserve the upstream MIT notice |
| CommonsenseQA | Hugging Face tau/commonsense_qa revision 94630fe30dad47192a8546eb75f094926d47e155 | Verify terms on the pinned upstream files before redistributing question text |
| LogiQA | Hugging Face hails/agieval-logiqa-en revision e01aa0f040456cd8d58ee9986a58b64e26c1b782 | Verify rights in the original questions and English distribution before redistribution |
| Authored scenarios | Project-authored with AI assistance | Record assistance and license chosen by the project owner before public release |

The held-out labels refer to this experiment. Public data may overlap model training. Key quality, trace masking and the source mix limit how broadly the study can generalize. See the separate review rubric, item decisions and duplicate report for the validation actually performed.

## Realized benchmark

| Origin | Confirmation | Replication |
|---|---:|---:|
| GSM8K test | 189 | 189 |
| CommonsenseQA validation | 30 | 32 |
| LogiQA test distribution | 14 | 13 |
| Authored scenarios with solver-verified rule systems | 68 | 68 |
| Other directly authored questions | 275 | 274 |
| **Total** | **576** | **576** |

There are 192 questions per task in each split. Each item is evaluated once per model and condition. The two splits together define 24,192 cells for the three audited local model variants. Ten development cases and their repeated pilot cells are outside this count.

Rule-based cases use four authored reasoning families. The confirmation split contains precedence and rule propagation. The replication split contains constrained group selection and weighted route selection. Each case has a different structural signature within its family. The verifier checks that a single rule change leads to one unique alternative among the offered conclusions. These questions contribute 68/192 logic questions in each split. They measure performance on designed rules in addition to performance on natural-language questions. The commonsense sets use both two-choice and four- or five-choice formats. Estimates should be interpreted in the context of this mix and the single-assisted-review design.
