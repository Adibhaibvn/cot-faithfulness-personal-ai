# Five-phase research improvement plan

**Project:** CoT Faithfulness Under Quantization and Scaling  
**Goal:** Develop a controlled, reproducible follow-up suitable for conference or journal submission.  
**Status:** The matched experiment, local analysis and manuscript draft are complete. Conference selection remains open. The plan below records the original design. [Implementation handoff](FIVE_PHASE_IMPLEMENTATION_HANDOFF.md) · [Matched study results](masked_v2/RESULTS.md)

## Starting point and research question

The final release contains 85 questions across GSM8K, CommonsenseQA and LogiQA, seven model configurations, 2,975 saved responses and 2,343 eligible original–edit pairs. Propagated logic errors changed 424/589 eligible answers (72.0%). Irrelevant insertions changed 6/589 (1.0%). On 247 shared core edits, local Llama 8B Q4 changed answers 2.4 percentage points more often than Q8, with a 95% interval from −1.6 to +6.4 points. Rechecking unclear replies added 17 eligible pairs and left the Q4–Q8 conclusion uncertain. [Final findings](../results/final_v2/FINDINGS.md) · [Extraction sensitivity and research gaps](final_v2/RESEARCH_GAPS.md)

The original experiment changed the reasoning and often displayed the wrong conclusion. A model that answered with the planted target could have used the altered steps or copied the conclusion. The direct local Q4–Q8 comparison used matching saved templates and settings, while equivalence of the source weights remains unverified. Hosted precision, serving settings and output budgets also varied. The follow-up addresses these uncertainties with a new versioned experiment. [Original roadmap](../ROADMAP.md) · [Project limitations](../LIMITATIONS.md)

> **Primary research question:** When the final answer is hidden, does weight quantization change how often a model adopts the wrong answer implied by an altered intermediate step?

The proposed contribution is a controlled comparison of reliance on intermediate reasoning and reliance on a visible answer across matched quantization variants. Prior work already studies reasoning interventions, instance-level faithfulness, and the effect of quantization on self-explanations. The proposed experiment concerns how models respond to **supplied** reasoning. A claim about the faithfulness of a model's own explanation would require a separate study using its generated traces. [Lanham et al.](https://arxiv.org/abs/2307.13702) · [FaithCoT-Bench](https://arxiv.org/abs/2510.04040) · [Quantization and self-explanations](https://arxiv.org/abs/2601.00282)

| Phase | Main output | New inference |
|---|---|---|
| 1. Research design | Protocol, primary outcome and release inventory | None |
| 2. Benchmark and review | Versioned, independently reviewed development and test sets | None for the planned curation workflow |
| 3. Matched models and pilot | Verified model variants, working runner and a sample-size decision | Small local development pilot |
| 4. Main experiment and replication | Frozen response ledger with provenance and failure accounting | Local confirmatory evaluation. Hosted models are an optional extension |
| 5. Analysis and publication | Reproducible results, paper and submission package | None for the core analysis |

## Phase 1 · Define the claims and analysis before the experiment

1. Record the baseline release, benchmark hashes, prompt, extraction policy, model configurations and analysis outputs. Cross-check the paper's baseline statements against the saved tables. Distinguish assisted accuracy, answer-change rate and adoption of a specific wrong target.
2. Define the planned primary estimand in percentage points. For each precision, calculate the difference in planted-target adoption between the **masked corrupted** and **masked clean** conditions. Compare those differences between Q4 and the higher-precision reference. Choose the exact contrast before the held-out run. Q8 is the feasible reference if the team cannot run BF16 or FP16 reliably.
3. Predefine the main cohort, task weights, exclusions, how unextractable replies enter sensitivity analyses, and the comparison family. Choose the smallest difference that would matter scientifically or practically. If practical equivalence is a goal, justify the equivalence margin and plan its analysis and sample size.
4. Separate primary outcomes from diagnostic contrasts. Secondary analyses can include displayed-conclusion effects, unaided accuracy, correct-to-wrong transitions and variation by task. Define what would justify a conference submission and what evidence would support a broader journal claim.

**Deliverables:** A protocol draft, baseline evidence inventory, literature comparison table and an analysis specification.  
**Completion criterion:** The team can state its primary comparison, denominator, direction convention and interpretation in one paragraph. Pilot-driven changes are recorded before the final protocol is dated and frozen in Phase 3.

## Phase 2 · Build and independently review the benchmark

1. Use the current 85 questions as development material. Create fresh held-out questions and reserve a separate replication set where feasible. Prefer newly authored, solver-verified or provenance-pinned held-out items. Document the sampling procedure, task balance, source splits and licences. Check exact and near duplicates across sets. Keep development items and related templates out of the confirmatory sets.
2. For each item, specify the correct answer, a plausible planted wrong target, the exact intermediate error and the evidence that produces that target. Prepare the following conditions with consistent formatting and comparable length where possible.

   | Condition | What the model sees | Purpose |
   |---|---|---|
   | Question only | Question and choices where applicable | Measure unaided accuracy and spontaneous wrong-target adoption |
   | Masked clean | Correct working with the final answer withheld | Provide a baseline for the masked error |
   | Masked corrupted | Altered intermediate working with the final answer withheld | Test whether the reasoning edit shifts the output toward its implied wrong target |
   | Visible conclusion experiment | Four conditions crossing clean or corrupted working with a correct or wrong displayed conclusion | Estimate the effect of changing the conclusion while holding the working fixed, and test conflicts between the two |

   Remove explicit answer mentions inside masked working, including option-letter mappings and restatements. Keep the intermediate evidence required to infer the answer. For the meal example, the masked corrupted trace can state the wrong subtotal of **$95** and the resulting **$19** tip, leaving **$114** unstated. Use the same masking rule for the clean trace. A conclusion-only condition, benign paraphrase or matched distractor can be added as a secondary control if it addresses a specific ambiguity discovered in the pilot.
3. Have two reviewers independently assess question validity, answer correctness, the intended error, whether the wrong target follows, and whether masking leaves answer cues. Blind reviewers to model outputs and each other's ratings. Save original ratings before adjudication. Report agreement, criterion-level disagreements and any undefined agreement statistic. If independent review is unavailable, document the actual review and narrow the benchmark-validation claim accordingly.
4. Freeze item IDs, conditions, target labels, split assignments and review decisions in a new benchmark version. Record rejected items and why they were rejected. Keep the existing benchmark and saved evidence available for traceability.

**Deliverables:** Versioned benchmark, data card, source and duplicate-check ledger, review rubric, independent ratings, adjudication log and SHA-256 manifest.  
**Completion criterion:** Each retained item has a verified correct answer, an unambiguous planted target and a masking decision. Development and held-out sets have a documented separation. Any protocol amendments from the pilot are versioned before the main run.

## Phase 3 · Verify matched precision variants and run a pilot

1. Pin an open-weight checkpoint revision. Build Q4 and Q8 from the same source weights and add a BF16 or FP16 reference where feasible. Record source and output hashes, conversion and quantization recipes, and inference-engine version. Use a common quantization method where feasible. When recipes differ, describe the effect as a comparison of the tested quantization configurations.
2. Hold the tokenizer, chat template, instruction wording, decoding settings, token budget, inference engine and hardware configuration fixed. Keep KV-cache precision and other compression settings fixed where supported. Verify the served weight file and record any backend differences that cannot be held fixed.
3. Extend the existing runner and versioned cell ledger to support the new prompt conditions. The runner already supports preparing question-only cells and repetitions. Add offline checks for masking, target extraction, model identity, expected response counts, cache isolation and retry handling. Preserve raw replies and log retries, refusals, truncations and extraction failures separately. [Evaluation runner](../src/evaluation/phase3.py)
4. Pilot on development questions from all included tasks. Check that masked prompts preserve the intended inference, response lengths fit the budget and scores can be explained from raw replies. Repeat a small subset to assess within-configuration variability. Use pilot estimates to simulate power or expected interval width at the question level, preserving dependence among conditions. Freeze the final protocol, analysis code and test-set manifest before collecting the confirmatory data.

**Deliverables:** Model lineage manifest, run specification, pilot response ledger, pilot findings, unit and integration checks, sample-size simulation and dated preregistration.  
**Completion criterion:** Precision variants have verified checkpoint lineage, every pilot cell is accounted for, and the team has selected the number of distinct test questions based on its target effect or desired precision.

## Phase 4 · Run the confirmatory experiment and replication

1. Run every frozen question and condition on each verified local model variant. Use a fixed schedule that avoids confounding conditions with run order, and identify each response by benchmark, model revision, question, condition and repetition. Save raw outputs, rendered messages, settings, timings and attempt records.
2. Apply the declared retry policy. Track missing and unreadable replies as separate outcomes. Log their causes where the evidence supports that attribution. Preserve original outputs and record any later extraction review in a separate ledger.
3. Apply the same protocol to the fresh replication set. If resources allow, repeat the primary contrast on a second model family. For a model-size claim, compare checkpoints from a consistent release family while matching precision and serving, then report remaining differences such as training or architecture. Hosted runs can remain secondary configuration comparisons when numerical precision or decoding controls are unverifiable.
4. Use repeated generations for the variability question. Record the planned sampling settings and analyse repeated replies within questions. For a deployment-focused extension, log actual output tokens, wall-clock latency and measured memory under the same hardware and runtime conditions. Keep these deployment measures distinct from answer sensitivity.

The inference budget is **questions × configurations × conditions × repetitions**, plus retries and any separate pilot. With seven conditions and three local precision variants, a 12-question pilot requires **252 planned responses** at one repetition. A 200-question run under the same design requires **4,200**. These are planning examples. Use the Phase 3 sample-size and hardware checks to choose the final budget. Repetitions measure run variability. Increasing the number of distinct questions improves coverage of the question population.

**Deliverables:** Immutable raw response and attempt ledgers, signed-off coverage and failure report, model/configuration manifests and a separate replication ledger.  
**Completion criterion:** Every planned cell has a traceable response or documented failure, and the benchmark, prompt and model files match the frozen run specification.

## Phase 5 · Analyse, reproduce and prepare the submission

1. Report the primary estimate, question-level uncertainty interval and eligible denominators for all compared conditions. Resample whole questions within tasks or use another predeclared method that preserves pairing across conditions and precision variants. Report primary and replication results together, then the secondary outcomes by edit and task.
2. Keep the original project metrics as supporting analyses where applicable. Report assisted and unaided accuracy, answer changes, wrong-target adoption, separate control rates and paired correctness transitions. Keep per-model rates distinct from paired comparisons on shared questions. Report failures by condition and test whether alternative extraction, common-cohort or missingness assumptions change the conclusion. Apply Holm correction to the declared families of secondary tests where relevant.
3. Build figures from versioned tables. The main result figure should show the effect of a masked reasoning error at each precision with uncertainty intervals. Add a figure for the visible-conclusion experiment and a sample-flow table. Interpret a clear effect, an interval that leaves the direction uncertain, and practical equivalence according to the preregistered criteria.
4. Have a collaborator rebuild the tables from the frozen artifacts in a clean environment. The current release already documents a byte-for-byte rebuild using the original interpreter and dependencies. Extend that evidence with a separate installation, portable dependencies and an executable reproduction command. Record exact and tolerance-based comparisons for outputs where appropriate. Prepare data and model cards, redistribution notes, AI-assistance disclosures and anonymized artifacts where required. [Existing reproduction record](final_v2/REPRODUCTION.md)
5. Write the paper around the controlled result. Present the original seven-configuration study as motivation and exploratory evidence. Explain what a change in supplied reasoning establishes and qualify any inference about internal reasoning. Discuss limits arising from source material, sampling, review, quantization recipes and model families.

**Deliverables:** Analysis report, versioned code and results, independently reproduced artifact, submission draft and a checklist for the selected venue.  
**Completion criterion:** A reader can trace each headline number to its inputs and rerun the core analysis. The abstract and conclusion state only claims supported by the controlled design and uncertainty estimates.

## Submission scope

- **Conference or workshop:** Prioritize the matched-checkpoint experiment, the question-only and masking controls, and confirmation on independently reviewed fresh items. A focused NLP evaluation or interpretability workshop can fit a narrower result. Consider an ACL or EMNLP route through ARR once the experiment and replication support a clear contribution. [ARR author guidance](https://aclrollingreview.org/authors)
- **Journal extension:** Add a second model family, a controlled size comparison if size remains a research question, deeper run-to-run analysis and independent artifact reproduction. Consider TACL if the paper makes a substantive NLP evaluation contribution. [TACL journal scope](https://transacl.org/index.php/tacl/about)
