# Remaining local-model evaluation

Prepared 18 November 2026.

| Model | Quantization | Saved/planned | Extractable |
|---|---|---:|---:|
| llama3.2-3b | Q4_K_M | 425/425 | 425 |
| llama3.1-8b-q8 | Q8_0 | 425/425 | 419 |
| gemma2-9b | Q4_0 | 425/425 | 424 |

Order: Llama 3.2 3B, Llama 3.1 8B Q8, Gemma 2 9B. Requests were sequential with the model outermost. Each model first received a predefined 15-cell integration prefix covering all three tasks. These cells are retained once in its 425-cell cohort; no prompt tuning or answer-accuracy selection occurred. Prefix events are recorded in model_events.jsonl.

The same 85-question repaired benchmark, exact messages, temperature 0, seed 0, 1024-token cap and conservative extractor were used as in the preceding cohort. Model digests/templates and actual quantization labels were verified and recorded. Gemma is Q4_0, not Q4_K_M. No cloud or Gemini requests were made by this local extension.

Total responses: 1275; missing: 0; API/transport errors: 0; response categories: {'response_received': 1274, 'truncated': 1}; unextractable: 7.

Local Q4/Q8 checks: {'Q4_format': 'Q4_K_M', 'Q8_format': 'Q8_0', 'chat_template_hash_match': True, 'saved_parameters_match': True, 'weight_revision_equivalence': 'not independently established from model aliases'}. These support protocol comparability; they do not prove identical upstream weight revisions.

The older remaining-local-v1 directory is an unexecuted preparation snapshot superseded before inference. Use this v2 directory. Existing local 8B Q4 and OpenRouter responses were preserved and never rerun.

The six-model index links source records rather than overwriting or silently relabelling raw files. It preserves cohort/run identities. Model order and software provenance differ and are recorded; prompt/benchmark/decoding equivalence is checked. Hardware, serving determinism and identical underlying weight revisions must not be assumed solely from model names.

Next: Phase 4 across four local and two OpenRouter models, with paired Q4/Q8 comparisons, clustered uncertainty, task-macro sensitivity and explicit missingness. Gemini remains excluded; question-only controls and repeated trials have not been run. The benchmark is assistant-reviewed, has unequal task counts, and measures sensitivity to supplied reasoning rather than directly exposing internal faithfulness.
