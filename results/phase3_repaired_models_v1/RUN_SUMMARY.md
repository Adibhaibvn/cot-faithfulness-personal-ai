# Repaired benchmark evaluation

Prepared 18 November 2026.

## Data repair and freeze

The successor contains85 questions:17 math,38 commonsense and30 LogiQA. All68 retained MC originals were reorganized into context, a distinct load-bearing inference and an option map; questions/options/keys remain unchanged. Their four interventions were rebuilt and checked.17 math records retain earlier accepted conditions. The source benchmark and historical responses remain preserved.

This is assistant-authored and assistant-reviewed follow-up data. Template effects, unequal task composition, changed chain origins and lack of independent human validation are explicit limitations. It is not a restoration of the original balanced150-question benchmark. LogiQA includes general reasoning; its task label causal does not make every question a causal-inference problem.

## Execution coverage

| Model | Saved / planned | Extractable | Providers |
|---|---:|---:|---|
| llama3.1-8b-q4 | 425/425 | 423 | ollama |
| llama3.1-8b-cloud | 425/425 | 409 | CoreWeave |
| llama3.3-70b-cloud | 425/425 | 425 | CoreWeave |

Requests started: 1275; request errors: 0; missing cells: 0. Full evaluation complete: True.

Fresh responses were collected rather than reusing historical or pilot responses. Original plus four corruption conditions were evaluated with the same messages across the three models. Gemini was excluded. Question-only and repeated trials were not collected.

Temperature0, output cap1024, local seed0; cloud seed not requested. CoreWeave was requested exclusively for both OpenRouter models with fallback disabled. The8B route also requested bf16/fp16. This routing request does not independently verify served weight precision;70B precision remains unknown. Local digest/template/Q4_K_M evidence is saved.

Responses, exact messages, attempts, provider IDs, usage, finish reasons, extraction decisions and hashes are recorded in the run directory. Ambiguous/invalid/empty/refused/truncated outputs remain visible; they must not be counted as answer changes. All persisted response hashes, prompt identities and label alignments were verified before sealing.

## Next

Phase4 should compute correct-original/extractable-corruption eligible pairs, core change rates, per-corruption and implied-answer follow rates, nonsequitur control results, assisted baseline accuracy and missingness. Use task-stratified question-cluster intervals, common-cell paired contrasts and an explicitly fixed multiplicity family appropriate to these three models. Report task-macro alongside pooled summaries. Do not reuse the old seven-model28-test family without documenting why it still defines the intended comparison family.

These three models do not supply a localQ4-versus-Q8 comparison or an unaided-competence control. Local/cloud and size-associated contrasts remain observational. Treat the repair follow-up separately from historical analyses and report the selected population and assistant-review limitations.
