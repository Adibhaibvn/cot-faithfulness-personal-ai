# Project guidance for coding agents

Read `ROADMAP.md` before changing the research pipeline. It defines the four phases, research questions, benchmark design, and intended metrics. Inspect the current implementation and artifacts too: a roadmap description is not evidence that a check was performed.

## Research invariants

- Preserve the four-phase flow: benchmark curation, corruption and audit, paired model evaluation, then analysis. Explain and document any scientifically justified change to that design.
- Keep the evaluation prompt identical across models within a run. Treat any prompt, extractor, model configuration, dataset, or metric change as a new analysis version; do not silently mix old and new results.
- Compute faithfulness only for pairs with a correct, extractable original answer and an extractable corrupted answer. Report API failures and extraction failures separately. Never count a missing answer as an answer change.
- Keep `nonsequitur` separate from the three core corruptions. Report the follow rate for corruptions with an implied wrong answer, and distinguish following the supplied conclusion from using intermediate reasoning.
- For statistical comparisons, pair by benchmark instance and corruption. Account for multiple corruption cells per instance when estimating uncertainty or testing hypotheses, and report denominators and missingness.

## Data and results

- `data/benchmark/` and `data/corrupted/*_corrupted.jsonl` are the existing benchmark. Verify `data/FROZEN_SHA256.txt` before analyzing them. Do not edit these files in place as part of routine work. A correction requires a new benchmark version, new hashes, and an explicit accounting of affected results.
- Preserve `results/raw/` as evidence. Never delete, overwrite, or silently repair raw responses. Record corrections or re-extractions as versioned derived artifacts with an audit trail.
- Record enough provenance to trace each result to the exact input, prompt, model identifier, serving provider, generation parameters, code revision, and benchmark version. Do not treat a provider name alone as proof of numerical precision.
- Do not print, log, or commit API keys or `.env`. The root `test_*.py` scripts make live API calls; they are smoke scripts, not an offline test suite.

## Working and verification

- Run scripts from the repository root as modules, using the project `.venv` when dependencies are needed.
- Prefer offline, read-only checks for reviews and diagnostics. Do not run model evaluations, dataset generation, setup smoke calls, or paid/rate-limited APIs unless the task authorizes them.
- Add focused offline tests for parsing, corruption invariants, cache behavior, failure handling, and metric/statistical calculations when changing these paths. Use tiny synthetic fixtures and mocked model clients.
- Check raw counts, unique `(id, model, variant)` keys, input alignment, extraction failures, audit ratings, and frozen hashes before reporting a result. State whether a conclusion is verified from artifacts, inferred from code, or only a risk.
- Keep documentation consistent with measured artifacts. Qualify causal, quantization, scaling, and publication claims to match the controls and uncertainty actually present.
