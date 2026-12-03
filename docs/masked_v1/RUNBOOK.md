# Reproducing the masked follow-up

Confirmation and replication are complete. To reproduce the current results from saved responses, use the [Phase 5 reproduction guide](../masked_v2/REPRODUCTION.md). The commands below document the pilot and held-out execution.

Run from the repository root with the project Python environment. The experiment uses a local llama.cpp server for inference. Obtaining the upstream weights once requires access to the public model registry. Store weights outside version control. The build verifies the registry layer length and SHA-256 before generating both Q4_0 and Q8_0 files from the same full-precision input. The full-precision model is the descriptive reference. The primary comparison is Q4_0 versus Q8_0.

```sh
.venv/bin/python -m src.followup.benchmark
.venv/bin/python -m src.followup.models /private/tmp/masked-study-llama32-3b-weights
.venv/bin/python -m src.followup.runner /private/tmp/masked-study-llama32-3b-weights results/masked_v1/pilot development
.venv/bin/python -m src.followup.analysis results/masked_v1/pilot results/masked_v1/pilot_analysis
```

The development pilot schedules ten questions × seven conditions × three model variants and repeats one question per task, for 273 responses. A separately recorded 21-response integration diagnostic used the installed historical Q8 model. Its responses belong exclusively to its diagnostic ledger.

The signed-off benchmark and both planned schedules are bound to the pilot decision and code before held-out inference. Use a new version for the expanded benchmark, and a new results directory for each split. The commands below are for the completed benchmark version and require a balanced bank of 192 reviewed questions per task per split.

```sh
.venv/bin/python -m src.followup.preregister data/masked_v2 results/masked_v1/pilot_direct_analysis/decision.json /private/tmp/masked-study-llama32-3b-weights/lineage.json review/masked_v2/preregistration.json
.venv/bin/python -m src.followup.runner /private/tmp/masked-study-llama32-3b-weights results/masked_v2/test test --benchmark data/masked_v2 --direct-answer --decision results/masked_v1/pilot_direct_analysis/decision.json --registration review/masked_v2/preregistration.json
.venv/bin/python -m src.followup.runner /private/tmp/masked-study-llama32-3b-weights results/masked_v2/replication replication --benchmark data/masked_v2 --direct-answer --decision results/masked_v1/pilot_direct_analysis/decision.json --registration review/masked_v2/preregistration.json
.venv/bin/python -m src.followup.analysis results/masked_v2/test results/masked_v2/test_analysis
.venv/bin/python -m src.followup.analysis results/masked_v2/replication results/masked_v2/replication_analysis
```

The runner saves raw payloads, rendered messages, attempt ledgers and model-level coverage. When resuming, use the identical version and output directory. Each response has a unique question, condition, model and repetition. The analysis validates the planned grid, response hashes, extraction and attempt reconciliation before estimating effects. The original baseline is reproducible with the separate command in [the baseline reproduction record](../final_v2/REPRODUCTION.md).

## Pilot amendment

The original development run revealed insufficient four-way extraction in logic. The dated format amendment adds a second pilot. Use its decision for subsequent held-out runs with the same direct-answer flag. The original unconstrained run's analysis intentionally reports the incomplete primary denominator and cannot produce a size decision.

```sh
.venv/bin/python -m src.followup.runner /private/tmp/masked-study-llama32-3b-weights results/masked_v1/pilot_direct development --direct-answer
.venv/bin/python -m src.followup.analysis results/masked_v1/pilot_direct results/masked_v1/pilot_direct_analysis
```

The fresh installation for the reproduction check uses the CPython 3.11 dependency pins in requirements.txt in this directory. The phase-specific run specification carries the exact evaluated code snapshot.

## Phase 2 release and Phase 3 verification

Use the publish command only after the assisted review ledgers meet the balanced sample-size decision. It verifies item keys and masking conventions, checks question overlap, then writes the new dataset, its ratings, source record and manifest together. The legacy masked benchmark is the pilot input.

```sh
.venv/bin/python -m src.followup_curation.freeze data/masked_v2
.venv/bin/python -m src.followup.benchmark --directory data/masked_v2
.venv/bin/python -m src.followup.pilot_audit results/masked_v1/pilot_direct results/masked_v1/pilot_direct_analysis/decision.json /private/tmp/masked-study-llama32-3b-weights
```

The pilot audit checks the archived response and attempt ledgers, source snapshot, pinned weight hashes, GGUF format codes, tokenizer metadata, runtime and recalculated sample-size decision without making model calls. The saved audit is the evidence referenced by preregistration. [Pilot audit](../../review/masked_v2/PILOT_AUDIT.json) · [Review rubric](../../review/masked_v2/REVIEW.md) · [Staging status](../../review/masked_expansion/STAGING_STATUS.json)

The benchmark and preregistration were created on 3 December 2026 in the project timezone. Each split has 576 held-out questions and 12,096 planned cells. The archived model lineage is byte-identical to the lineage used for preregistration. [Benchmark data card](../../review/masked_v2/DATA_CARD.md) · [Registered protocol and schedules](../../review/masked_v2/preregistration.json) · [Archived model lineage](../../review/masked_v2/model_lineage.json)
