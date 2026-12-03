# Independent human review handoff

The second assistant pass reviewed all 189 extraction packets and 34 corruption
packets. Its decisions are in `judgments.json`, with applied records and analysis
under `results/adjudicated_v1/`. These are assistant judgments, not independent
human validation. No new inter-rater agreement claim has been made.

## Files to give reviewers first

- `extraction_packet.jsonl`: response, task and allowed letters, without model,
  variant, question, gold answer, old extraction or assistant proposal.
- `corruption_packet.jsonl`: question/options and both chains, without previous
  ratings or assistant flags.
- `../ADJUDICATION_PROTOCOL.md`: the decision rules and scope limitations.

Keep `source_map.json`, `judgments.json`, prior ratings and model statistics away
from reviewers until their own initial decisions have been saved. Use separate
files for each real reviewer; never overwrite the assistant ledger or generated
packets. Record each reviewer's identity, role, date, status, answer where relevant,
verbatim evidence span, reasoning, and packet/response hashes.

## Priorities after an initial independent pass

1. Resolve the 65 extraction decisions differing from the stored answer, including
   the two recovered historical failures and any subjective prose commitments.
2. Resolve the six corruption conflicts with both saved raters, visible in
   `results/adjudicated_v1/corruption_decisions.csv`:
   C002, C009, C010, C014, C020, C022.
3. Resolve the three unclear corruption decisions: C004, C023, C028.
4. Confirm the two defective math originals (`math_014`, `math_031`) and resolve
   original-chain ambiguities (`math_023`, `math_039`, `math_049`, `causal_036`).

The requested full independent validation requires real independent reviewers.
This document prepares that work; it does not claim their ratings already exist.
Only compute a new human agreement statistic once actual paired ratings exist.

## Recommended research sequence

Freeze a successor benchmark after resolving input/semantic decisions, verify
model identity and write run manifests, then decide the exact targeted rerun
scope. Run a question-only control on the finalized questions if retaining the
competence/scaling interpretation (1,050 planned response cells at 150 questions
and seven models). Neither new model calls nor edits to benchmark-v1 are executed
by preparing this handoff.
