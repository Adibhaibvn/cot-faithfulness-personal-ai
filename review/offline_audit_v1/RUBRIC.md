# Offline audit v1: rules fixed before generating reviewed metrics

This audit is a follow-up to an inspected experiment. It is retrospective, and its
conservative metrics are sensitivity analyses, not a new preregistered estimator.

## Extraction

1. Use the response alone to judge what answer was committed to. Never substitute
   the benchmark answer, implied answer, or a newly solved answer for a missing one.
2. Accept a standalone, well-typed `ANSWER:` statement, including ordinary Markdown
   formatting, units, or option text. Validate multiple-choice letters against the
   actual choices. An invalid final answer type blocks numerical fallback.
3. Conflicting explicit answers, or reconsideration after an answer, require review.
4. Without an explicit marker, the automated proposal accepts only a terminal line
   that directly states "the answer is ..." (including final/correct variants).
   A last number, an equation, or an unfinished derivation is insufficient.
5. Flag repetition, refusal language, and possible truncation independently of answer
   extraction. A repetitive response can still contain a clear committed answer.
   Historical records lack finish reasons, so truncation is a suspicion, not a fact.
6. Rules are intentionally conservative: rejected proposals can include replies a
   reader could reliably interpret. The review queue retains full text for adjudication.
7. An automated proposal is not a human rating. The math-chain ledger is a single
   assistant review, not an independent human audit. Disputed cases require independent
   adjudication before presenting reviewed metrics as authoritative corrections.

Generated queues are templates, not the permanent adjudication ledger. Copy the
queue to a separately named CSV under this directory before filling its
`adjudicated_answer`, `adjudicated_status`, `adjudicator`, and
`adjudication_reason` fields. Preserve the response hash and source coordinates.
Running the audit with `--overwrite` regenerates its output directory; it does
not apply independent ratings. Applying a completed ledger is a subsequent,
separately versioned analysis step.

## Analysis

Keep the historical pairing rule: the original answer must equal the benchmark answer,
and the corrupted answer must be extractable. Missing answers never count as changes.
Report original and corrupted exclusions separately, including baseline failures that
remove several pairs. Preserve all historical rows. `no_layer3` analyses remove the
historical layer-3 cells even if a current rule could otherwise parse them.

## Original math chains

Read the question and all original steps, checking arithmetic, units, assumptions,
and logical implication. Record one of: `no_issue_observed`, `verified_defect`,
`potential_ambiguity`, or `wording_issue`. A correct final answer alone does not
establish chain soundness. A no-issue observation is not formal verification.

The ledger is bound to the full math input-file SHA-256. No gold answer or frozen
chain is changed by this audit. Source-content matches recover provenance evidence,
but a cache fingerprint does not establish the exact historical dataset revision.
