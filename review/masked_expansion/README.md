# Held-out expansion and review record

The selected design uses 192 questions per task in confirmation and another 192 per task in replication. At seven conditions, three configurations and one repetition it schedules 24,192 local generations. The direct-answer development pilot was completed before choosing this design. Its projected interval width is a design estimate from ten development questions.

The original eighteen fresh items provide three items per task in each split. The math candidate ledger supplies 189 additional arithmetic questions per split, with a pinned GSM8K test source, checked calculator expressions, changed intermediate results, propagated targets and a duplicate screen. The source exclusion ledger records why candidates were skipped. Solver checks establish numerical consistency. The semantic ledger records the final arithmetic decisions and reserve replacements.

The choice candidate ledger contains assisted review decisions on pinned CommonsenseQA validation and LogiQA test questions. The two masked texts must support different outcomes without restating their options. Ambiguity, duplicated answer choices and underdetermination are reasons for exclusion. Source order is fixed by the salted hash of each original row ID. The everyday scenario notes are candidates for single-use authored questions. Counting permutations of the same small set of scenarios as independent questions would overstate the study's coverage.

No held-out result belongs to these curation files. The experiment must use the sealed reviewed inputs, not intermediate candidate ledgers.

Run `.venv/bin/python -m src.followup_curation.readiness` to compare the frozen starting bank and reviewed source decisions against the design capacity. Authored logic proposals use six rule families. Exhaustive enumeration checks each original and counterfactual key. Rule families are assigned exclusively to test or replication. The wording duplicate screen and assisted item review still determine which proposals can enter the benchmark.

The numerical audit independently re-parses the saved clean and altered expressions, verifies the two answers, checks the localized edit against the pinned source, and checks that equation structures stay on one side of the split. The selector excludes proposals with an intermediate value that could refer to more than one earlier quantity. The refreshed ledger has 189 numerically verified math proposals in each split. Arithmetic verification leaves question wording and the intended role of the quantity for semantic review. [Numerical audit](math_numeric_review.json) · [Sampling and exclusions](math_sampling.json)

A separate semantic ledger records accepted and rejected math candidates with item-specific reasoning. The reserve contains the remaining digest-ordered questions in each existing split, so rejected questions can be replaced without moving a template between sets. The source-choice and accepted math ledgers are screened together against the expanded candidate pool and the archived development questions. Authored logic scenarios have their own notes, with distinct scenario families and a stated inference edit for each question. [Math semantic review](math_semantic_review.tsv) · [Overlap report](reviewed_overlap.json) · [Authored logic candidates](logic_authored.tsv)

## Reviewed staging set

The assembler combines the starting retained items, the accepted arithmetic and source-choice decisions, and explicitly reviewed authored choices. It screens all staged questions against each other and the archived benchmark with the frozen lexical threshold. Source scenario families are allocated as groups, balancing the counts before any held-out responses. The early renamed logic exercises remain proposals. The frozen bank includes a separate set of verifier-checked cases with distinct structural signatures in four split-specific families.

Run `.venv/bin/python -m src.followup_curation.assemble /private/tmp/masked-stage-new` to inspect the current staged inputs, including source ledger hashes and per-split shortfalls. Add `--require-capacity` for the exact target-size check. This staging command does not freeze the experiment. [Authored scenario review](everyday_review.tsv) · [Candidate overlap screen](reviewed_overlap.json)

The expansion is frozen as masked-v2. Both held-out schedules were verified against the audited sample-size decision. [Final benchmark status](STAGING_STATUS.json) · [Benchmark manifest](../../data/masked_v2/manifest.json) · [Preregistration](../masked_v2/preregistration.json)
