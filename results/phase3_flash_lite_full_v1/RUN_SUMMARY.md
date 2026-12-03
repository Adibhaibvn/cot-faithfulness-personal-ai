# Gemini 3.5 Flash-Lite completed benchmark

425 unique cells: 15 unchanged pilot responses plus 410 new responses. Pilot responses remain in their original file with original run identities; reuse_ledger.jsonl and cohort_response_index.jsonl record exact source lines, hashes and lineage.

Extractable answers: 424/425. Continuation request errors: 1; missing cells: 0. Statuses: {'response_received': 425}. Finish reasons: {'STOP': 425}.

Every returned provider model identifier is gemini-3.5-flash-lite, matching the explicit request. Frozen benchmark and exact prompts match the earlier six-model cohort. There are 17 math, 38 commonsense and 30 LogiQA questions, each with five conditions. No benchmark or earlier raw response was modified.

Generation: temperature 0, 8192-token cap, provider-default thinking, no seed, one trial. Other six models used a 1024-token cap; the decoding difference limits causal cross-model interpretation. Flash-Lite replaces the originally proposed Flash model as a documented scope change; prior Flash/3.6 diagnostics remain separate. No cloud numerical precision is established by model identity.

Pacing: 15-second minimum interval, sequential calls; bounded two attempts/cell, 450 new-request ceiling, at least 60-second transient cooldown, 30-second minimum interval after 429, immediate daily-quota stop. Provider errors and attempts remain visible. The 500-RPD allowance is user-reported, not independently established. Measured latency_s includes pacing waits and must not be reported as pure provider inference latency.

The three-task pilot was gated on format/identity/token completeness, not accuracy, and retained once. Quality failures are preserved rather than retried. This assistant-reviewed benchmark has unequal task counts; no question-only controls or repeated inference trials were collected.

Next: Phase 4 eligible-pair metrics, separate nonsequitur control, implied-answer follow rates, paired question-cluster uncertainty and Holm correction, task-macro sensitivity, matching figures and reproducible release. Then final documentation and project walkthrough.
