# Benchmark v2 candidate: screened historical subset

123 questions: {'commonsense': 47, 'math': 32, 'causal': 44}. Each retained question has all five historical conditions.

This is a retrospective, assistant-screened subset, not a repaired 150-question benchmark or independently validated successor. Unqueued items retain earlier validation status. Task counts are unequal; report per-task results and task-macro sensitivity. Selection used post-experiment validity findings and can induce selection bias. Frozen v1 is preserved.

The three task JSONL files retain unchanged source records. exclusions.json documents whole-question quarantine. repair_proposals.json contains two original-only drafts, outside the candidate evaluation set. Historical results may be reanalyzed for retained identical inputs, but their exact historical model/prompt provenance is incomplete. Do not mix a new control run with old responses as if they were one matched run.
