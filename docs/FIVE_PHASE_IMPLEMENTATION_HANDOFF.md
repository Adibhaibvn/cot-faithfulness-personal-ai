# Five-phase study implementation and continuation handoff

Prepared 3 December 2026, Asia/Kolkata. Repository root is `/Users/test/Desktop/cot-faithfulness-personal-ai`.

## Current state

Phases 1–4 are complete. The Phase 5 analysis, figures, local reproduction and manuscript draft are available. The venue-neutral Word manuscript is ready for author review while the conference is being selected.

| Improvement phase | Status |
|---|---|
| 1. Claims and analysis specification | Complete |
| 2. Benchmark and review | Complete under the approved single assisted-review fallback |
| 3. Matched models, pilot and preregistration | Complete |
| 4. Confirmation and replication | Complete. All 24,192 responses collected and validated |
| 5. Analysis, reproduction and submission | Local analysis and venue-neutral draft complete. Conference selection and submission remain |

The held-out results and next steps are in the Phase 5 documents. The earlier procedures below record how the experiment was prepared and run. [Results](masked_v2/RESULTS.md) · [Reproduction](masked_v2/REPRODUCTION.md) · [Word manuscript](masked_v2/Research_Manuscript.docx) · [Markdown draft](masked_v2/SUBMISSION_DRAFT.md) · [Submission checklist](masked_v2/SUBMISSION_CHECKLIST.md)

## Phase 1 — Claims and analysis specification

### Implemented work

- Wrote the follow-up protocol, baseline evidence inventory, literature comparison table and analysis specification.
- Selected Q4_0 versus Q8_0 from one matched local checkpoint as the primary comparison. F16 is a descriptive reference.
- Defined the outcome as adoption of an item-specific planted wrong target.
- Defined the primary contrast as the masked-corrupted minus masked-clean adoption difference at Q4, minus the same difference at Q8. Report in percentage points. A positive value means the reasoning edit increases target adoption more under Q4.
- Specified equal task weighting. Compute the contrast within math, commonsense and logic, then average the three task estimates equally.
- Defined primary eligibility as all four masked Q4/Q8 outputs being extractable with verified identity, using the first repetition. An empty task makes the task-balanced estimate undefined.
- Kept the separate faithfulness/change measure restricted to a correct extractable clean answer paired with an extractable edited answer.
- Specified question-level bootstrap uncertainty with 10,000 draws within tasks, preserving conditions and configurations together.
- Specified missing-answer bounds, explicit-final-answer sensitivity, secondary descriptive contrasts and separate confirmation/replication reporting.
- Set a five-percentage-point interval half-width design target. An interval crossing zero does not establish practical equivalence.

### Evidence and scope

The exploratory release contains 2,975 unique responses across 85 questions and seven configurations. Its baseline inventory records 2,343 eligible pairs and the limitations of visible conclusions and unresolved historical Q4/Q8 upstream lineage. These numbers describe the archived study. The matched follow-up addresses a different controlled question.

The intervention concerns supplied intermediate reasoning and answer selection under a response constraint. Claims about internal reasoning, general model scaling or all quantization methods require additional evidence.

### Files to read

- [Protocol and baseline inventory](masked_v1/PROTOCOL.md)
- [Direct-answer decoding amendment](masked_v1/DIRECT_ANSWER.md)
- [Baseline release manifest](../results/final_v2/manifest.json)
- [Baseline findings](../results/final_v2/FINDINGS.md)
- [Baseline reproduction record](final_v2/REPRODUCTION.md)

## Phase 2 — Benchmark creation and review

### Frozen benchmark

The new benchmark is `data/masked_v2/`. Its manifest verifies 1,162 items comprising ten selected development cases and 1,152 held-out questions. The complete archived development pool contains 85 historical questions and was included in overlap screening.

| Split | Math | Commonsense | Logic, stored as causal | Total questions | Planned responses |
|---|---:|---:|---:|---:|---:|
| Confirmation, stored as test | 192 | 192 | 192 | 576 | 12,096 |
| Replication | 192 | 192 | 192 | 576 | 12,096 |
| Total held-out | 384 | 384 | 384 | 1,152 | 24,192 |

Each held-out question has seven conditions and three model configurations, with one repetition. Each model therefore has 4,032 cells per split and 8,064 across both splits.

### Implemented conditions

1. Question only.
2. Masked clean working.
3. Masked corrupted working.
4. Clean working with a correct visible conclusion.
5. Clean working with a wrong visible conclusion.
6. Corrupted working with a correct visible conclusion.
7. Corrupted working with a wrong visible conclusion.

Each retained question has a correct key, a distinct planted target, a localized intermediate error and review rationale. Masked traces withhold the final answer while retaining the intermediate evidence needed for inference.

### Sources and review

| Origin | Confirmation | Replication |
|---|---:|---:|
| GSM8K test | 189 | 189 |
| CommonsenseQA validation | 30 | 32 |
| LogiQA test distribution | 14 | 13 |
| Solver-verified authored rule systems | 68 | 68 |
| Other authored scenarios | 275 | 274 |
| Total | 576 | 576 |

The approved review method is a single assisted review. The same assistant authored and reviewed some questions. The record contains item-specific acceptance decisions and source rejection decisions. Independent human agreement, Cohen's kappa and independent adjudication are unavailable under this fallback. Describe the actual review method in future work and the paper.

Arithmetic checks verify clean and altered computations alongside semantic review. Four formal logic families contribute 136 solver-verified questions overall. Confirmation uses precedence and rule propagation. Replication uses constrained subset selection and weighted route selection. The rule solver checks unique, different offered outcomes after a single rule change. These designed cases account for 68 of 192 logic questions in each split.

Commonsense questions include two-choice and four- or five-choice formats. Public-source questions may overlap model training. Solver-generated structural diversity and lexical screening are limited evidence of broader reasoning diversity.

### Duplicate checks and freeze

The frozen review records 760,896 pairwise wording comparisons. Maximum token-set Jaccard similarity was approximately 0.582, below the 0.65 screening threshold. Recorded template-family separation checks passed. The comparison includes the archived development pool and the retained held-out bank.

Frozen benchmark manifest SHA-256 is `4aeb0099d6e756953d957955b208a5b8c7aa0975085fa2a4ff8a34c8a60f17a0`.

### Evidence locations

- [Frozen manifest](../data/masked_v2/manifest.json)
- [Data card, source revisions and redistribution notes](../review/masked_v2/DATA_CARD.md)
- [Review method and solver verification](../review/masked_v2/REVIEW.md)
- [Curation overview](../review/masked_expansion/README.md)
- [Final staging status](../review/masked_expansion/STAGING_STATUS.json)
- `review/masked_expansion/` contains semantic math decisions, source-choice decisions, authored item ledgers, solver scenarios and overlap reports.
- `src/followup_curation/` contains assembly, screening, freeze and solver implementations.

Before public redistribution, check the source terms recorded in the data card and choose the project-authored material's license.

## Phase 3 — Matched precision builds, pilot and preregistration

### Matched local models

The study uses Llama 3.2 3B instruction weights from a pinned Ollama registry F16 source. Q4_0 and Q8_0 were built from that same source. The archived lineage records source/output hashes, the quantizer and inference-engine identities, settings and tokenizer evidence.

Current local weight directory is `/private/tmp/masked-study-llama32-3b-weights`. It contains `source.gguf`, `q4.gguf`, `q8.gguf` and `lineage.json`. The recorded executables are under `/Applications/Ollama.app/Contents/Resources/`, including `llama-server` and `llama-quantize`.

The local engine uses the recorded llama.cpp server. Installed Ollama tags alone are insufficient to identify the evaluated files. Temporary-directory contents may disappear after cleanup or a machine change. Confirm availability and hashes before resuming. If relocating files or changing runtime affects identity validation, inspect the version-binding code and record the change explicitly.

### Pilot history and amendment

| Cohort | Responses | Role |
|---|---:|---|
| Historical Q8 integration diagnostic | 21 | Runner integration diagnostic |
| Initial matched unconstrained pilot | 273 | Revealed extraction problems |
| Matched direct-answer pilot | 273 | Audited pilot used for sample-size selection |

The initial matched pilot had 22 unextractable Q4 replies, 17 Q8 replies and 17 F16 replies. No logic questions qualified for the four-output primary pairing. One Q4 response reached the generation limit.

A dated amendment introduced matched direct-answer grammar. It permits the ANSWER prefix with an offered option letter or numeric answer. The grammar uses the available answer format and choices, with no gold or target label. This changes the decoding conditions and limits the study's claim to answers under that response constraint.

The amended pilot returned 273 of 273 extractable responses, 91 per model. It covers ten questions, all three tasks, all seven conditions and an extra repetition of one question per task. Original and amended pilot ledgers remain separate.

### Sample size and preregistration

The simulation estimated interval half-widths of 7.29 points at 48 questions per task, 5.03 at 96 and 3.56 at 192. The selected design is 192 per task per held-out split. These are pilot-based projections from ten development questions, including only two logic questions. Achieved uncertainty must be reported from the held-out analysis.

The preregistration was created on 3 December 2026 in the project timezone. Its UTC creation date is 2 December. It binds the protocol, direct-answer amendment, pilot decision, audit, model lineage, code hashes, benchmark and both schedules.

A separate Python installation rebuilt the amended pilot analysis and size decision byte-for-byte. This was automated reproduction by the same assistant. A collaborator's independent reproduction of the completed held-out study remains a Phase 5 deliverable.

### Evidence locations

- [Model lineage](../review/masked_v2/model_lineage.json)
- [Pilot audit](../review/masked_v2/PILOT_AUDIT.json)
- [Preregistration](../review/masked_v2/preregistration.json)
- [Pilot narrative](masked_v1/PILOT.md)
- [Pilot sample-size decision](../results/masked_v1/pilot_direct_analysis/decision.json)
- `results/masked_v1/pilot_direct/` preserves run specifications, raw replies, attempt ledgers and coverage.
- `src/followup/runner.py` implements local execution and versioned response handling.
- `src/followup/analysis.py` implements reconciliation, contrasts and sample-size calculations.
- `src/followup/preregister.py` verifies the inputs bound by the registration.

At completion of Phases 2–3, 98 offline tests passed. All three historical frozen-data hash checks passed. Benchmark validation reported 1,162 items. The pilot audit reconciled the amended pilot and the actual local weight/runtime files.

## Phase 4 — Experiment execution record

### Before execution

Run from the repository root using the project environment. The following checks are offline. The pilot audit reads large weight files and can take time.

```sh
cd /Users/test/Desktop/cot-faithfulness-personal-ai
shasum -a 256 -c data/FROZEN_SHA256.txt
.venv/bin/python -m src.followup.benchmark --directory data/masked_v2
.venv/bin/python -B -m unittest discover -s tests -q
.venv/bin/python -m src.followup.pilot_audit results/masked_v1/pilot_direct results/masked_v1/pilot_direct_analysis/decision.json /private/tmp/masked-study-llama32-3b-weights
```

Validate the existing preregistration against current files without creating another registration.

```sh
.venv/bin/python - <<'PY'
import json
from pathlib import Path
from src.followup.preregister import confirmatory_inputs
registered = json.loads(Path('review/masked_v2/preregistration.json').read_text())
current = confirmatory_inputs(
    Path('data/masked_v2'),
    Path('results/masked_v1/pilot_direct_analysis/decision.json'),
    Path('/private/tmp/masked-study-llama32-3b-weights/lineage.json'),
)
assert {key: registered[key] for key in current} == current
print('Current inputs match the existing preregistration')
PY
```

Investigate any failure before collecting outputs. A scientific change to prompt, extractor, dataset, metric or model settings needs a new analysis version and an explicit amendment. Preserve the existing registration and evidence.

### Run confirmation, then replication

These commands perform local model inference and generate the 24,192 planned responses. They require the pinned local weights and runtime. Hosted API keys are unnecessary for this registered local experiment.

```sh
.venv/bin/python -m src.followup.runner /private/tmp/masked-study-llama32-3b-weights results/masked_v2/test test --benchmark data/masked_v2 --direct-answer --decision results/masked_v1/pilot_direct_analysis/decision.json --registration review/masked_v2/preregistration.json
.venv/bin/python -m src.followup.runner /private/tmp/masked-study-llama32-3b-weights results/masked_v2/replication replication --benchmark data/masked_v2 --direct-answer --decision results/masked_v1/pilot_direct_analysis/decision.json --registration review/masked_v2/preregistration.json
```

Use identical arguments and the same output directory to resume an interrupted run. Allow one active runner for a given output directory. Inspect errors and lock ownership before attempting recovery. Preserve original response rows and attempt ledgers.

### Completion checks

- [x] Both splits contain 12,096 unique response cells and no request failures.
- [x] Each model has 4,032 scheduled cells per split.
- [x] Actual question, model, condition and repetition keys match the frozen schedules.
- [x] Input messages and model identities match the registered run.
- [x] Raw outputs, rendered messages, settings, hashes, timings and attempt records are preserved.
- [x] Delivery errors, extraction failures, refusals and truncations are reconciled separately.
- [x] Confirmation and replication outputs remain traceable to their respective splits.

A second model family, model-size comparison and deployment-focused memory study are optional extensions. They require their own design and budget. The registered experiment can be completed with the current three configurations.

## Phase 5 — Analysis and submission procedures

### Generate the held-out analyses

These commands show how individual split analyses were generated. The release reproduction guide rebuilds both splits and the published tables and figures in one command.

```sh
.venv/bin/python -m src.followup.analysis results/masked_v2/test results/masked_v2/test_analysis
.venv/bin/python -m src.followup.analysis results/masked_v2/replication results/masked_v2/replication_analysis
```

Inspect both `analysis.json` outputs. Reconcile planned counts, attempts, raw hashes, extracted answers, denominators and exclusions before interpreting estimates. The existing code performs grid and evidence validation, but final report statements still need to be checked against actual artifacts.

Report the primary Q4-versus-Q8 contrast, question-level uncertainty, per-task eligibility, condition-level adoption/accuracy, visible-conclusion effects, missingness bounds and format sensitivity. Keep F16 descriptive and report the two splits independently. Preserve all condition cells for a question together when resampling. Apply Holm correction if inferential secondary testing is introduced within a declared comparison family.

### Render the prepared tables and figures

```sh
.venv/bin/python docs/masked_v1/render_results.py results/masked_v2/test_analysis results/masked_v2/replication_analysis results/masked_v2/figures
```

The renderer requires an unused output directory. It creates `condition_counts.csv`, `primary.csv`, `masked_effects.png` and `display_effects.png`. Inspect the figures and reconcile their underlying numbers with both analysis files. Add the narrative report, sample-flow presentation, captions and any additional publication figures needed by the selected venue.

### Reproduce and package

- [x] Rebuild held-out analysis in a separate clean environment using the recorded Python/dependency versions.
- [x] Compare tables exactly and record tolerances for numerical or graphical outputs where appropriate.
- [x] Save executable reproduction commands, input hashes, environment details and comparison results.
- [x] Record the clean local rebuild and who performed it. The project owner chose to proceed with manuscript preparation based on the local reproduction.
- [x] Record the data and model cards and assistance disclosure. Apply venue-specific artifact requirements after selecting a conference.
- [x] Assemble a versioned results release linking every headline value to its inputs.

### Write the submission

- [x] Write the controlled result, methods, uncertainty and replication findings.
- [x] Present the seven-configuration baseline as exploratory motivation.
- [x] Explain the supplied-reasoning intervention and direct-answer decoding constraint.
- [x] Disclose single assisted review, same-assistant authorship/review, public-source contamination risk, source/choice-format mix and formal logic family composition.
- [x] Limit precision claims to the tested checkpoint and quantization configurations.
- [x] Report achieved precision and missingness even if they differ from pilot projections.
- [ ] Select the venue and adapt the draft to its submission requirements.

Phase 5 is complete when a reader can trace headline results to frozen inputs and rerun the core analysis, and the final report, reproduction record and submission draft are available.

## Time and resource expectations

The amended pilot averaged approximately 0.28 seconds per Q4 response, 0.39 for Q8 and 0.49 for F16. Multiplying by 8,064 responses per configuration projects about 2.6 hours of inference. A planning allowance of 4–8 hours for Phase 4 includes startup, longer held-out prompts, retries and verification. Benchmark length, hardware contention and recoverable failures can increase this.

Allow roughly 2–4 working days for Phase 5 analysis review, figures, reproduction and a submission draft. Together, budget about 2–5 working days. These are estimates. Collaborator availability, licensing checks, results requiring investigation and manuscript revisions can extend calendar time.

## Evidence preservation and recovery

- Preserve `results/raw/`, all historical releases and both pilot cohorts as recorded evidence.
- Verify `data/FROZEN_SHA256.txt` for the historical benchmark. Corrections require a new benchmark version with affected results documented.
- Preserve `data/masked_v2/`, its review inputs and preregistration as the registered follow-up release.
- Keep credentials and `.env` out of logs and commits.
- Root `test_*.py` files make live API calls. The offline test command in this handoff uses `tests/`.
- Before changing registered scientific code, save the existing source/version evidence and decide how the change affects analysis versioning.
- If the machine changes or temporary weights disappear, recover the exact pinned files using archived lineage and recorded hashes. Validate the runtime and identities before resuming.
- Keep raw outputs intact when adding corrections or re-extractions. Store the new decisions separately with their reason and version.

## Immediate continuation point

For Phase 5 continuation, use the [verified release and reproduction workflow](masked_v2/REPRODUCTION.md) and the [submission checklist](masked_v2/SUBMISSION_CHECKLIST.md). The instructions above preserve the original run commands for traceability.
