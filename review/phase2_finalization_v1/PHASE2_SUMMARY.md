# Phase 2 finalization

All 400 variants of 100 Phase 1 originals received explicit assistant semantic decisions plus structural checks. Status counts: {'invalid_semantics': 109, 'valid': 227, 'unclear': 60, 'cosmetic_only': 3, 'invalid_protocol': 1}.

Retained 18 complete questions: {'math': 17, 'commonsense': 1, 'causal': 0}. Quarantined 82 whole questions. The full three-task study is NOT ready for Phase 3. No causal question passed all four semantic gates. This diagnostic subset must not replace the original three-task design without repair or an explicit scientific scope change.

The review identified inconsistent arithmetic propagation (including 35/3 followed by an unexplained integer, and 925*2/7 stated as265), intervention-revealing language, arbitrary MC conclusions, redundant/non-load-bearing deletions, implausible wrong-answer categories, and relevant rather than irrelevant controls. Some judgments are subjective uncertainty decisions, not verified factual defects. Full evidence and rationales are in corruption_decisions.jsonl.

The primary requirements remain unchanged: middle-step error with consistent propagation, one load-bearing deletion, one contextually plausible irrelevant insertion, and a plausible wrong conclusion. A copied downstream numeric operand alone is not restoration of its deleted derivation. Exact text flags are retained; three specifically reviewed cosmetic edits have explicit waivers rather than silent validator changes.

Prior assistant judgments and historical human ratings are retained alongside each new decision. This pass had prior context and is not independent human validation. The earlier C004/C023/C028 uncertainties remain excluded upstream; they have not been promoted to valid. No inter-rater coefficient is invented.

The freeze contains unchanged historical records only and is labelled diagnostic. Empty task files, if any, are deliberate and explained by the coverage gate. v1_mapping.jsonl accounts for all150 historical questions. The two Phase 1 math repair proposals remain separate; no repairs were generated or marked successful in this pass.

Next: resolve the coverage failure by repairing/rebuilding unsuitable MC interventions in a new candidate version, with the same rubric, then recheck all four conditions. Changing original chains must return through Phase 1. Only then begin the full Phase 3 evaluation. In parallel, Phase 3 runner/provenance improvements can be implemented offline. Old figures remain historical and are not updated results for this freeze.

Reproduce in a clean copy without these output directories: `.venv/bin/python -B -m src.audit.finalize_phase2`. No API or local-model calls. Existing destinations refuse overwrite.
