# Response-blinded second assistant pass

This review follows inspection of the experiment. The reviewing assistant has prior
project context; anonymization reduces direct answer/model cues but does not make
this an independent human audit. Reviewer type and that limitation must accompany
every released analysis. No new kappa or independent-rater agreement is claimed.

## Extraction decisions

Read the complete response without the model key, input question, gold answer,
implied answer, old extraction, or automated proposal. Use the response alone.

- Accept a well-typed explicit final answer, or an unambiguous prose commitment.
  A prose commitment can survive an unfinished explanatory clause if the chosen
  answer is already explicit and is not subsequently retracted or reconsidered.
- A correct-looking calculation is not itself evidence of a final commitment.
  Never solve the question to fill a missing answer.
- An invalid final `ANSWER:` type (such as a letter for math) blocks numerical
  fallback. Conflicting, retracted, or repeatedly reconsidered candidates remain
  ambiguous unless a clear final commitment resolves them.
- Refusals with no committed numeric/letter answer remain unresolved. Degeneration
  or apparent truncation does not automatically erase a previous unretracted answer.
- Record a verbatim evidence span and a concise explanation for every packet,
  including confirmations. Bind each decision to the response SHA-256.

## Corruption decisions

Read the question, options, original chain, and modified chain without previous
human ratings or assistant flags. Separate harmless discourse/formatting edits
from restored deleted content, extra substantive changes, and protocol departures.
Preserve uncertainty about subtlety, load-bearing steps, and ambiguous gold chains.

Use `valid`, `cosmetic_only`, `invalid_protocol`, `invalid_semantics`, or `unclear`.
First-step/final-step logic errors can be plausible wrong reasoning while failing
the specified middle-step-and-propagation intervention. Existing human ratings
remain evidence; disagreement with them is reported, not silently erased.

## Follow-up analysis and decision

Keep previous artifacts immutable. Apply response decisions only to queued cells;
retain stored answers elsewhere, clearly labeling the limited coverage. Compare
the full frozen benchmark with exclusion of newly judged invalid corruptions and
the two previously verified defective originals. Report unresolved corruption and
original-chain ambiguities separately as an additional sensitivity.

Retain the question-cluster inference and declared comparison families. Assess
whether input defects require a successor benchmark and whether unaided competence
requires a question-only control. Deciding that a new run is needed is not authority
to spend API credits, run models, or overwrite the frozen benchmark.
