# Repaired three-task follow-up benchmark

85 questions; task counts {'math': 17, 'commonsense': 38, 'causal': 30}. Original plus four perturbations per question.

All68 Phase1-retained MC originals were rewritten into context/inference/option-map chains, rechecked under the same best-answer rubric, and given four repaired perturbations. Questions, options and keys are unchanged.17 math questions retain their previously accepted historical conditions. All earlier exclusions remain traceable; this does not restore the original balanced150-question design.

The middle derivation is the load-bearing deleted unit. A surviving option label states the result but does not repeat that derivation. Logic errors change only the middle inference and dependent option-map/conclusion. Insertion uses a topic-related surface detail; conclusion swap changes the terminal letter only.

Authoring and semantic review are by the same assistant with prior context; validity is not independently human-certified. Shared templates and different chain origins between math and MC are limitations. Report per-task and equal-task-weighted estimates. The task named causal is LogiQA reasoning, not exclusively causal inference. New prompts/inputs must be evaluated as a new cohort; historical MC results cannot be reused. See ../../review/repair_validation_v1/.
