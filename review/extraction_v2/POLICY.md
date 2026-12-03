# Saved-response adjudication policy v2

This is a retrospective assistant review with prior project context. Review all 26 unresolved final-v2 responses. Preserve the original extractor decision and source hashes. Accept a final answer only when the response itself unambiguously endorses one available option or an explicit numeric result. Corrected quoted answer statements and terminal Therefore statements can qualify. An invalid explicit answer for the task takes precedence over a numerical mention in the explanation. Leave refusals, truncated reasoning without a final commitment and unavailable options unresolved.

A response that argues for an option without explicitly selecting it is a boundary case. Show it as a separate sensitivity. Never recover an answer from the input chain, gold key or a last-number fallback. Primary adjudication may use the wording of the response's explicit arithmetic conclusion. This policy does not modify raw records or final_v2. No model calls are part of this review.

Recompute estimates and paired comparisons with the original 28-test family. Also compare both extraction policies on the intersection of their eligible cells. Quantization uncertainty and serving/budget comparability remain separate empirical issues. Display configurations and avoid precision-only causal attribution beyond available controls.
