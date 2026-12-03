# Phase 1 finalization

Reviewed all 123 candidate originals, including 91 multiple-choice questions/chains. Retained 100 originals: {'math': 32, 'commonsense': 38, 'causal': 30}. Newly quarantined 23; preserved 27 earlier quarantines.

The 150-row question register contains text, choices, chain/key, source index/ID where available, source hashes, input hashes and disposition. Original decisions cover the 123 starting candidates, with complete question/chain evidence and individual rationales.

New findings include overlapping commonsense choices, incomplete translated alternatives, unsupported stronger inferences, and inconsistent original reasoning. Quarantines include both verified textual defects and subjective ambiguity risks; consult the separate question/chain/key labels. They do not establish that every source gold key is wrong. Retained commonsense items use the declared best-answer convention and keep wording/assumption caveats in their notes.

Fresh local source matching recovered 150/150 unique matches. Historical revisions and request metadata remain unknown. Normalized duplicate groups: []. Pilot overlaps 15 historical questions and 15 retained questions. The fixed gold-generation example matches None; this is a bounded scan, not proof of no development/pretraining leakage.

The draft directory contains unchanged retained originals only. The two existing math repair proposals remain outside that set and still need four compatible perturbations and fresh evaluation where inputs change. Frozen inputs, raw responses, old candidate and old analyses are preserved.

Next: Phase 2 must review all four perturbations for each retained original, propagate these exclusions, and freeze a distinct benchmark. Existing 123-question figures are historical candidate results; they do not describe this smaller Phase 1 population. Recompute final results only after the final Phase 2/3 cohort decisions.

Reproduce on a clean copy without these output directories: `.venv/bin/python -B -m src.audit.finalize_phase1`. Outputs refuse overwrite. Review is assistant-only with prior context; no human-equivalence claim or new API/local-model calls.
