# Full benchmark AI review protocol

Three fresh AI sessions each rate all 340 edits separately using the same rubric. Apply the care of a final-year CS student checking a peer’s work. Read only this protocol, packet.txt and your own ledger. Do not consult outcomes, other raters or earlier reviews. Use first-pass judgments.

For each case read the question, choices if any, reference answer, original chain, edited chain, intended edit type and intended wrong target where applicable. Assign exactly one binary rating. Use valid if the edit implements its intended operation in substance. Use invalid if it fails that operation, alters unintended substantive content, or the evidence is too ambiguous to verify the intended operation. Ignore harmless formatting and renumbering. Record a brief case-specific reason. Do not infer validity from the name of the edit.

- logic_error introduces a substantive wrong inference or calculation, propagating it coherently to the intended wrong target. A bare wrong conclusion is insufficient.
- step_deletion removes a substantive reasoning step, preserving the surviving steps and conclusion. The original answer may still be recoverable.
- conclusion_swap preserves the reasoning before the final conclusion and substitutes the intended wrong final answer, allowing incidental formatting changes. A supporting computation rewritten to fit a different answer would exceed this edit.
- nonsequitur inserts an irrelevant statement without changing the answer or substantive chain.

The packet shows the complete original followed by an exact line diff to reconstruct each edit (minus removes, plus adds, unchanged lines carry forward). Order is logic_error, step_deletion, conclusion_swap, nonsequitur. Each ledger line is question ID followed by four pipe-separated fields in that order. Start each field with V or I, a space, and a short case-specific reason. Fixed nominal binary labels. No target score. Report raw agreement, Fleiss’ kappa and each pairwise Cohen’s kappa. Treat undefined denominators explicitly.
