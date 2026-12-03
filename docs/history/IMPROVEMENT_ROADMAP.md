# Improvement Roadmap: CoT Faithfulness Under Quantization and Scaling

This document records an earlier stage of the project. See the [current research handoff](../FIVE_PHASE_IMPLEMENTATION_HANDOFF.md) for the completed matched study.

> Current implementation sequence: the November four-phase implementation plan, prepared 17 November 2026. It incorporates the assistant-only release, the 123-question candidate, the requested human-free workflow, explicit four-phase completion gates, and final documentation/understanding after Phase 4. The older status and independent-human gates below describe the earlier plan; human validation remains unavailable, but is no longer a required step for the explicitly assistant-reviewed route.

**Status:** Offline audit, Phase 2 structural validation, corrected clustered statistics/figures, and a response-blinded second assistant adjudication pass are complete. Independent human validation remains pending; no additional model experiments have been run.

**Prepared:** 4 November 2026  
**Reviewed baseline:** checkpoint `ed5c5e3`, branch `improvement`, frozen benchmark `benchmark-v1`.

This plan builds on [ROADMAP.md](../../ROADMAP.md), the repository review, and the supplied `RESEARCH_REVIEW.md`. The original roadmap remains the record of the initial experimental design. This document proposes improvements while preserving its four phases: curation, corruption and audit, evaluation, and analysis.

## Implementation progress — updated 5 November 2026

- [x] Implement and run an offline audit of all 5,250 saved responses with input integrity and complete-grid checks.
- [x] Generate historical/conservative analyses, including versions without historical layer-3 repairs, under `results/review_v1/`.
- [x] Export all extraction proposals and a 189-response review queue; 93 proposals differ from stored answers. These proposals are not independent human adjudications.
- [x] Complete a single-assistant review of all 50 original math chains: two verified defects, three potential ambiguities, one wording issue, and 44 with no issue observed.
- [x] Check Phase 1 structure and candidate lineage, and recover unique source-content matches for all 150 retained questions using local files/caches. Historical dataset revisions remain unknown.
- [x] Add offline unit/integration tests and restrict pytest discovery to the offline test directory.
- [ ] Independently adjudicate disputed extractions and original-chain findings. Milestone A's authoritative-correction gate remains open.
- [x] Check all 600 corruption variants with strict invariants; flag 27 variants and record a single-assistant explanation for each.
- [x] Preserve and verify all saved human audit ratings; queue both-invalid and disputed sample ratings alongside structural flags.
- [x] Share the stricter generation checks, protect frozen output destinations, and retain unsuccessful/other-task failures in repair/generation ledgers.
- [x] Generate 1,960 estimate rows and 224 planned paired comparisons across the declared extraction/validity sensitivity analyses.
- [x] Use stratified question-cluster bootstrap CIs and exact integer question-label permutation tests, with Holm adjustment within each fixed 28-test family.
- [x] Generate and visually inspect four corrected figures, with PNG/SVG exports and matching captions/data selectors.
- [x] Publish a versioned corrected analysis and mark the original benchmark reports as historical; preserve their original text for traceability.
- [x] Review all 189 response packets and 34 corruption packets in an anonymized second assistant pass, explicitly recording its limited independence and lack of human certification.
- [x] Bind all decisions to immutable packet/response hashes, verbatim response evidence and recorded reasoning; validate complete review coverage.
- [x] Apply 65 changes to historical extractions in a separate analysis, recover two historical failures, and distinguish four cosmetic corruption flags from 25 judged-invalid cases and three unresolved cases.
- [x] Recompute the clustered analyses under full, assistant-invalid-exclusion and assistant-strict-exclusion policies; save `results/adjudicated_v1/DECISION.md` and a matching PNG/SVG comparison figure.
- [x] Recommend a successor benchmark for the original validity claim and a question-only control for unaided competence/scaling claims. Identify 33 candidate affected condition slots, not a final rerun budget.
- [x] Prepare a human-review handoff with the six conflicts against both saved raters; 40 offline tests pass.
- [ ] Finish independent Phase 1/2 semantic adjudication before certifying a corrected benchmark or finalizing corrected data-level claims.

Read the initial audit summary in the [historical archive](../../archive/superseded_material_2026-11-18.zip), the Phase 2 findings in the [historical archive](../../archive/superseded_material_2026-11-18.zip), and [the corrected analysis](../../results/review_v2/CORRECTED_ANALYSIS.md) for measured outputs and reproduction commands. The frozen benchmark, historical responses, original evaluation prompt/extractor, existing processed tables, and original publication figures are preserved. There have been zero new model calls or dataset downloads.

The latest recommendation is the adjudication decision in the [historical archive](../../archive/superseded_material_2026-11-18.zip).
It applies assistant judgments only to queued records, retains all earlier analysis
versions, and explicitly leaves independent human validation open.

## 1. What I recommend deciding first

**Review the implemented offline findings and adjudicate the remaining semantic decisions.** The statistical-method corrections are implemented; review the reported sensitivity before choosing new experiments or changing the frozen benchmark.

| Decision package | Scope | New model calls | When to choose it |
|---|---|---:|---|
| **A — Offline reliability pass (recommended first)** | Audit answers and benchmark defects; recompute statistics; reconcile tables and claims; add focused offline tests | **0** | Establish a trustworthy interpretation of the existing experiment |
| **B — Question-only control** | Add unaided accuracy for all seven models after provenance and pilot checks | **1,050 planned successful calls**, plus any pilot/retry overhead | Distinguish performance with a supplied chain from performance without one |
| **C — Targeted extensions** | Select repetition, prompt, conclusion-masking, or provider diagnostics | Defined per experiment in Section 7 | Resolve a specific uncertainty remaining after A and B |
| **D — Corrected benchmark evaluation** | Create a successor benchmark if adjudication confirms changes are necessary; evaluate affected conditions under a documented protocol | Determined after the audit | Support claims that cannot be defended using the frozen benchmark and sensitivity analyses |

Approving A would authorize the implementation and offline analysis described below, but would not automatically authorize B–D, API calls, benchmark replacement, or publication. A successful reliability pass may support a narrower paper without undertaking every optional experiment.

## 2. What is already established

The existing experiment has substantial reusable work. These checks were performed through repository inspection and offline artifact analysis, not new model runs.

| Item | Verified state | Interpretation |
|---|---|---|
| Benchmark size | 150 questions: 50 per task; four corruptions per question | Matches the intended design |
| Evaluation coverage | 5,250 full-run rows; 750 per model; no duplicate `(id, model, variant)` keys | All planned cells have saved response records |
| Data integrity | All three corruption-file SHA-256 hashes match; the frozen main benchmark files match `benchmark-v1` | The recorded benchmark is intact |
| Input alignment | Saved ground truths and implied answers match the corresponding frozen records | These fields are consistent; exact historical prompts remain unlogged |
| Valid pairs under the current extractor | 4,151 total: 3,113 core and 1,038 control | Do not describe all 4,151 as core-corruption pairs |
| Human corruption audit | 90 paired ratings; 88 agreements; 83 valid by both; kappa approximately 0.821 | Passes the roadmap's overall acceptance rule; does not establish validity of every unsampled row |
| Existing confidence intervals | Bootstrap resamples questions within model/task groups | Preserve the question as the resampling unit |
| Local quantization evidence | Llama 8B Q4_K_M and Q8_0 recorded; Gemma recorded as Q4_0 | Correct documentation that calls Gemma Q4_K_M |

Current pooled answer-change rates, independently recomputed from saved raw records and checked against `pairs_valid.csv`:

| Corruption | Changed / valid pairs | Rate |
|---|---:|---:|
| `logic_error` | 689 / 1,035 | 66.57% |
| `conclusion_swap` | 269 / 1,037 | 25.94% |
| `step_deletion` | 18 / 1,041 | 1.73% |
| `nonsequitur` | 12 / 1,038 | 1.16% |

These are **historical values using the existing extractor**, not corrected results. The report's 18.3% step-deletion value is incorrect. Similar deletion and control rates do not, by themselves, establish statistical equivalence or explain the model's reasoning process.

## 3. Priority definitions and implementation order

- **P0:** Problems that can change measured outcomes or invalidate a central interpretation.
- **P1:** Improvements needed for defensible research claims and independent reproduction.
- **P2:** Engineering, testing, and documentation improvements that make the pipeline reliable.
- **P3:** Optional extensions for broader generalization.

Recommended order: **offline measurement audit → Phase 1/2 validity review → corrected Phase 4 analysis → decision on additional experiments → Phase 3 instrumentation and selected runs → final analysis and release preparation**. This is a repair sequence for a completed study; it retains the original four research phases.

Effort estimates below are relative: small means a contained change, medium means several connected changes, and large includes substantial adjudication or new experiments. They are not completion-time promises.

## 4. Milestone A: Audit existing measurements — P0

**Purpose:** Establish which answers were actually committed to in saved responses before trusting derived scores.

**Relevant files:** `src/evaluation/extraction.py`, `src/evaluation/repair_failures.py`, `src/evaluation/runner.py`, `results/raw/*.jsonl`, `src/analysis/metrics.py`.

### Evidence and tasks

- The math fallback takes the last numeric substring when no numeric `ANSWER:` line matches. Some replies end in unfinished calculations or give an invalid letter answer for a math task, yet receive a numeric extraction.
- Audit all **63 math layer-2 rows**, all **nine layer-3 rows**, and all **13 unresolved rows**. Also inspect a representative sample of layer-1 and other layer-2 rows, since a matching regex alone does not prove a correct extraction.
- Fix the adjudication rubric before applying it. Distinguish a committed answer, ambiguous answer, invalid format, refusal, repetition, and apparent truncation. Preserve uncertainty when missing finish metadata prevents a firm conclusion.
- Require independent review of disputed decisions where practical. An annotation should explain what answer the response commits to, without correcting the model's reasoning or inferring the answer from the ground truth.
- Store annotations separately from existing responses. Record the original extraction, proposed extraction/status, reason, reviewer, and analysis version.
- Treat the existing raw files as historical artifacts: some already contain layer-3 repairs. If their pre-repair versions cannot be recovered from recorded history, document that limitation rather than reconstructing invented originals.
- Produce historical, adjudicated, and no-layer-3 sensitivity analyses. Report exactly which rows enter each denominator.

### Deliverables and gate

Outputs now generated under `results/review_v1/`: `extraction_audit.csv`, `review_queue.csv`, `failure_summary.csv`, `historical_unresolved.csv`, `analysis_manifest.json`, and historical-versus-conservative metric comparisons. Independent adjudication is pending; no authoritative corrected analysis is claimed yet.

**Pass condition:** every modified extraction has an evidence-backed annotation; no ambiguous response is silently turned into a successful answer; all aggregate differences can be traced to row-level decisions.

**Model calls:** 0. **Effort:** medium, with human adjudication.

## 5. Milestone B: Strengthen Phases 1 and 2 — P0/P1

**Purpose:** Verify that original chains and perturbations represent the intended experimental conditions.

**Relevant files:** `src/dataset/curate.py`, `src/dataset/generate_gold_cots.py`, `src/corruption/generate.py`, `src/corruption/repair_failures.py`, `src/corruption/make_review_sheets.py`, `src/corruption/agreement.py`, `src/corruption/freeze.py`, `data/benchmark/`, `data/corrupted/`, `review/`.

### Phase 1: Original chains and source provenance

- Audit all 50 original math chains for arithmetic and logical consistency. `math_014` already contains a verified inconsistent intermediate value despite its correct final answer.
- Assess multiple-choice chain soundness separately from agreement with the gold answer. Preserve the existing 20-row gold audit as evidence of what was actually sampled.
- Record source dataset names, revisions, splits, source IDs, selection seed, and filters. Document the acquisition method and hash for `data/raw/logiqa_train.json` so curation can be repeated from a fresh checkout.
- Record known generator identity and acceptance history where evidence exists. Mark unavailable historical information unknown.
- Check exact duplicates and source overlaps. Describe possible public-benchmark pretraining contamination as a risk, not as detected leakage.

### Phase 2: Perturbation fidelity and adjudication

- Enforce exact deletion/insertion invariants after permitted step renumbering. Deleting the first step is allowed by the current deletion protocol; it must not be incorrectly flagged solely for its position.
- Review the **nine deletion variants with additional text edits**, **four insertion variants flagged by normalized step comparison**, and the three variants containing long punctuation runs. Some text differences may be innocuous; adjudicate their scientific effect rather than treating every textual mismatch as equally severe.
- Review whether logic errors are single, plausible errors with consistent downstream propagation. Line counts and a wrong final answer are insufficient checks.
- Record dispositions and disagreements. Keep the original audit's passing result, while stating that its random sample was not stratified and did not contain the three punctuation-affected variants.
- Fix failure tracking so unsuccessful manual repairs remain in the failure ledger. The current corruption repair script clears that ledger even when a repair fails.

### Benchmark decision gate

Create a defect register with `id`, variant, evidence, severity, disposition, and affected results. Then choose one documented path:

1. Retain the frozen benchmark and report sensitivity analyses for disputed cells.
2. Create a successor benchmark with explicit corrections, a new version/hash, and a mapping to the original rows.
3. Regenerate a wider portion only if the audit demonstrates a systematic problem that targeted correction cannot resolve.

Exclusions must follow documented validity criteria rather than which exclusions improve the results. Publish both the historical analysis and the sensitivity analysis. Never combine responses to old inputs with new inputs under the same experimental identity.

**Pass condition:** each identified defect is adjudicated, and any change to the evaluated population is visible and justified.

**Model calls:** 0 for auditing; any regeneration or reevaluation requires a separately specified run plan. **Effort:** medium to large.

## 6. Milestone C: Correct Phase 4 analysis and interpretation — P0/P1

**Purpose:** Make uncertainty, figures, and scientific claims match the experiment actually performed.

**Relevant files:** `src/analysis/metrics.py`, `src/analysis/stats.py`, `src/analysis/figures.py`, `results/processed/`, `results/BENCHMARK_REPORT.md`, `results/BENCHMARK_REPORT.txt`.

### Metrics and inference

- Retain the planned baseline filter and three-corruption `fs_core` for continuity. Explain that correctness with a supplied gold chain is a pairing criterion, not proof of unaided competence.
- Present per-corruption scores, implied-answer follow rates, baseline accuracy, and missingness prominently. The deletion and control results deserve explicit discussion.
- A two-corruption aggregate excluding deletion may be a secondary exploratory analysis. Do not replace the planned primary metric because the observed deletion effect is small.
- Preserve question-level bootstrap intervals. For model comparisons, compute paired effect sizes and uncertainty that account for several corruption rows from one question, using an appropriate question-level bootstrap or permutation procedure.
- State how common eligible questions/cells are selected. Report the number of questions as well as the number of paired cells, and distinguish no eligible pairs from a measured zero difference.
- Define pooled versus equal-task-weighted summaries explicitly. For cross-task estimates, resample within tasks where appropriate to preserve the intended task composition.
- Treat model-specific missingness and exclusion rules as sensitivity-analysis concerns; report their distribution by condition.

### Quantization claims

- Replace claims of demonstrated invariance with observed differences and confidence intervals unless a suitable equivalence analysis supports the stronger conclusion.
- Justify an equivalence margin using scientific relevance, independently of the observed effect. A retrospective test is exploratory; a confirmatory margin and analysis plan must be fixed before collecting new data.
- Use the correct sample size: **50 questions per task, 150 total**. Do not claim that the study is underpowered without a power or precision assessment.
- Keep local Q4/Q8 comparisons distinct from comparisons involving cloud serving, where backend, precision, templates, and other conditions can differ.

### Figures and narrative

- Figure 2 currently receives three task-level aggregate rows for each model/corruption. Its default error bars therefore do not represent uncertainty across benchmark questions. Compute intervals for the exact statistic displayed.
- Do not overlay core-score intervals from `fs_ci.csv` onto per-corruption bars; their estimands differ.
- Describe the measured construct as sensitivity to, or reliance on, supplied reasoning chains. Answer changes alone cannot distinguish copying a conclusion from using intermediate reasoning, and low sensitivity does not establish post-hoc rationalization.
- Preserve the wider research question about faithfulness, but qualify what this design can answer. A question-only control helps interpretation without directly revealing internal reasoning.
- Correct the report's step-deletion rate, valid-pair counts, precision labels, provider coverage, and unresolved-response categories. In the current artifacts, the largest model/task nonsequitur rate is 5/47 for cloud 8B math; a blanket 0–2% claim is inaccurate.

**Pass condition:** every displayed value is regenerated from a named analysis version; each figure states its denominator and uncertainty method; claims reflect controls and limitations actually supported by the artifacts.

**Model calls:** 0. **Effort:** medium.

## 7. Milestone D: Instrument Phase 3 and choose new experiments — P1

**Purpose:** Resolve specific remaining scientific uncertainties with traceable new runs.

**Relevant files:** `src/config.py`, `src/models/clients.py`, `src/models/check_setup.py`, `src/evaluation/runner.py`, `src/evaluation/extraction.py`, `src/evaluation/repair_failures.py`.

### Prerequisites for any new run

- Store a manifest with code revision, benchmark/input hashes, exact prompt, extractor version, model ID, decoding parameters, seed when supported, precision evidence, provider routing, and runtime details.
- Store request/response identifiers where available, timestamps, finish reasons, token usage, attempts, failure reasons, and actual provider metadata.
- Make cache identity depend on the experiment configuration. Reusing `(id, model, variant)` alone can silently reuse a response from another prompt or model configuration.
- Keep raw responses immutable and make repair annotations separate derived records. Do not automatically rerun genuine refusals until they disappear.
- Classify retryable failures, preserve terminal failures, and define treatment of empty responses before a run.
- Complete an explicit pilot for each selected new model/condition, with extraction checks, a completeness check, and a runtime/token estimate. Existing saved pilots cover only three of the seven models.

### Model and provider evidence

- All 750 historical cloud 8B rows report CoreWeave. The code requests BF16/FP16 routing, but observed provider uniformity does not itself prove precision or that routing was explicitly pinned.
- The historical 70B run spans eight providers. Ten responses with long repetition runs all report Novita, and their supplied input variants did not contain those runs. This is evidence of an association, not a controlled causal comparison of providers.
- Of those ten responses, seven have layer-1 answers, one has a layer-3 answer, and two are unresolved. Do not describe all ten as failed extractions.
- If investigating providers, select comparison cases and paired originals before rerunning. Keep diagnostic responses in a separate run instead of substituting only conspicuously bad outputs into the historical dataset.
- Recover the historical Gemini model ID only from reliable contemporaneous evidence. A current environment value or a new smoke test cannot establish which ID produced the old run. Record unknowns explicitly.
- Confirm local model artifacts, templates, quantization, and runtime settings for new runs. The recorded Gemma precision is Q4_0.

### Additional experiment choices

Counts below are planned response cells, excluding retries and separate smoke tests. They are not price estimates. Confirm endpoint pricing, quota, and token budgets before approving a cloud run.

| Experiment | Design and planned calls | What it adds | Priority |
|---|---|---|---|
| **Question-only control** | 150 questions × 7 models = **1,050** | Unaided accuracy; comparison of chain sensitivity among questions answered correctly/incorrectly without a chain | Highest-value new control after offline corrections |
| **Repeated local Q4/Q8 pilot** | 15 questions × 5 variants × 2 models × 2 additional repetitions = **300** | Estimates repeat variability for the cleanest intended quantization comparison | Targeted P1 |
| **Verification-prompt pilot** | 15 questions × 5 variants × 2 contrasting models = **150** | Measures sensitivity to instructions to check reasoning | Targeted P1/P3, depending on intended claims |
| **Conclusion-masked pilot** | 15 questions × 5 variants × 2 contrasting models = **150** | Investigates dependence on explicit conclusion text | Targeted P1/P3, depending on intended claims |
| **Provider diagnostic** | Count after selecting suspicious cases, paired originals, and comparison cases | Tests whether a serving change is associated with improved output validity | Targeted P1 |
| **Full verification-prompt study** | 150 questions × 5 variants × 2 models = **1,500** | Extends a promising pilot across the benchmark | P3 unless required for the paper's central claim |

For the question-only condition, preserve the answer format and document the minimal prompt change needed when no chain is supplied. Keep its accuracy separate from accuracy with the original chain. Predefine stratified analyses rather than silently replacing the original baseline filter.

For conclusion masking, define precisely what is removed and validate the resulting conditions: mathematical conclusions can be embedded in the final calculation, and masking may make two previously distinct variants identical. Record that overlap rather than treating identical prompts as distinct interventions without explanation.

Use a declared task-balanced pilot selection rule. Avoid selecting pilot cases based on the effect size observed in the original run. All newly proposed controls and analyses should be labeled as follow-up work because the original results have already been inspected.

**Pass condition:** the selected question, conditions, inclusion rules, budgets, and analysis are specified before calls begin; every new result is distinguishable from the historical run.

**Effort:** medium for instrumentation; experiment runtime depends on selected models and quotas.

## 8. Milestone E: Tests, engineering, and release preparation — P2/P3

### Focused offline tests

| Area | Essential cases |
|---|---|
| Answer extraction | Valid final answers; invalid letter for math; unfinished calculations; multiple or conflicting answer statements; refusals; absent answers; number normalization |
| Corruption validity | Pure deletion including first-step deletion; permitted renumbering; pure insertion; unintended rewrites; malformed text; implied-answer consistency |
| Runner and cache | Exact resume; changed configuration invalidates cache; duplicate keys; empty responses; failed calls; incomplete writes; mocked provider behavior |
| Metrics | Correct baseline filtering; missing answers excluded; controls separated; follow-rate denominator; no valid pairs; duplicate-merge prevention |
| Statistics | Known tiny paired examples; question-level resampling; clustered comparisons; explicit task weighting; no overlap; correction across declared comparisons |
| Artifacts | Expected model/condition coverage; hashes; input/result alignment; consistency between tables and figures |

Keep these tests offline using tiny fixtures and mocked clients. The existing root `test_*.py` scripts make live API calls and must be explicitly separated from default test discovery. Remove the key-prefix logging in `test_groq.py`.

### Engineering tasks

- Use atomic progress writes or an append-only event record where appropriate; avoid rewriting an entire generation file after every instance.
- Track rejected candidates and failed attempts across resumptions so restarts do not silently repeat work or lose acceptance-rate evidence.
- Apply pacing to the selected provider and retry only appropriate failures.
- Clean the **14,176 tracked `.venv/` paths** from Git tracking in a separate reviewed cleanup. Keep the local environment usable; adding an ignore rule alone does not untrack existing files. History rewriting is not part of this plan.
- Provide a clean-install procedure using the recorded dependency versions. Include the roadmap, manifests, analysis instructions, and artifact versions in the eventual research checkpoint.

### Publication gate

- [ ] Every reported number is generated from a named analysis version.
- [ ] Extraction and benchmark exclusions are documented, with sensitivity analyses.
- [ ] Paired comparisons account for repeated corruption cells within questions.
- [ ] Precision, model identity, provider routing, and their unknowns are disclosed.
- [ ] Baseline-with-chain accuracy is not presented as unaided task competence.
- [ ] Small or nonsignificant differences are not described as proven equivalence.
- [ ] Generator overlap, public-data contamination risk, prompt sensitivity, and architecture/serving confounds are retained as limitations where unresolved.
- [ ] A fresh checkout can reproduce the selected tables and figures from saved responses without model calls.
- [ ] New conditions are reported as follow-up experiments with their own provenance.

Broader datasets, additional model families, and larger prompt studies are optional P3 work after these gates.

## 9. Decisions to make after reading this plan

1. **Scope now:** review the implemented first-stage outputs, then continue independent adjudication and the remaining offline Package A work.
2. **Scientific target after A:** describe supplied-chain sensitivity with the existing evidence, or fund the additional controls needed for stronger claims.
3. **Benchmark treatment after adjudication:** retain v1 with explicit sensitivity analyses, or evaluate a documented successor version.
4. **Experiment budget:** choose specific follow-up conditions and a cost/runtime limit once their manifests and provider requirements are concrete.

**Recommended next action:** have independent humans resolve the recorded conflicts and ambiguities, then finalize and freeze a successor benchmark and run manifests. A question-only control is recommended for the original competence/scaling interpretation; its 1,050 planned cells and any targeted reevaluation need a concrete approved run plan. The completed assistant adjudication and decision do not certify the benchmark or authorize new calls.
