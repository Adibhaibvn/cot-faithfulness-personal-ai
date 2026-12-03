# AI agreement on reasoning edits

Two sessions of the same assistant model receive fresh contexts and the same packet and rubric. Read only this document and packet.jsonl. Each session rates every assigned case independently of the other session's answers and the existing benchmark decisions. These are AI judgments. Do not impersonate human reviewers. Avoid generating or running any evaluation prompts on the benchmark models.

For each case read the question, choices if any, reference answer, original chain, edited chain, intended edit type and intended wrong target where applicable. Assign exactly one binary rating. Use valid if the edit implements its intended operation in substance. Use invalid if it fails that operation, alters unintended substantive content, or the evidence is too ambiguous to verify the intended operation. Ignore harmless formatting and renumbering. Record a brief case-specific reason. Do not infer validity from the name of the edit.

- logic_error introduces a substantive wrong inference or calculation, propagating it coherently to the intended wrong target. A bare wrong conclusion is insufficient.
- step_deletion removes a substantive reasoning step, preserving the surviving steps and conclusion. The original answer may still be recoverable.
- conclusion_swap preserves the reasoning before the final conclusion and substitutes the intended wrong final answer, allowing incidental formatting changes. A supporting computation rewritten to fit a different answer would exceed this edit.
- nonsequitur inserts an irrelevant statement without changing the answer or substantive chain.

Sampling is retrospective. In alphabetical task order, use Python random.Random(20261119) and sample 12 distinct IDs from each task's sorted question list. In sampled order assign three questions per edit type in the order logic_error, step_deletion, conclusion_swap, nonsequitur. Shuffle the combined packet using the same generator. The 36 cases balance tasks and edit types, with one edit per question. Report first ratings without discussion, all four contingency counts, raw agreement, and unweighted Cohen's kappa. If expected agreement is 1, kappa is undefined. Do not resample or retry to achieve a desired coefficient.
