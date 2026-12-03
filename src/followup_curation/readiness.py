"""Count validated proposal capacity without freezing unreviewed questions."""
from collections import Counter
from pathlib import Path
import csv
import json

from src.followup.benchmark import items
from src.followup_curation.authored import authored_logic, everyday
from src.followup_curation.logic_bank import Scenario, items as logic_items
from src.followup_curation.validate_choices import reviewed
from src.followup_curation.review_math import reviewed as reviewed_math

REVIEW = Path('review/masked_expansion')


def readiness():
    sizing = json.loads((REVIEW/'SIZE_DECISION.json').read_text())
    per_task = 2 * sizing['distinct_questions_per_task_per_split']
    original, _ = items()
    source = Counter(r['task'] for r in original if r['split'] != 'development')
    arithmetic, math_rejected, math_pending = reviewed_math()
    with (REVIEW/'logic_scenarios.tsv').open() as stream:
        scenarios = [Scenario(r['name'],tuple(r['objects'].split('|')),r['location'])
                     for r in csv.DictReader(stream, delimiter='\t')]
    logic = logic_items(scenarios)
    accepted, rejected = reviewed()
    commonsense, excluded_commonsense = everyday()
    return dict(required_unique_questions_per_task=per_task,
                frozen_starting_bank=dict(source),
                arithmetic_accepted=dict(Counter(r['split'] for r in arithmetic)),
                arithmetic_rejected=len(math_rejected),
                arithmetic_primary_candidates_unreviewed=math_pending,
                solver_verified_logic_proposals=dict(Counter(r['split'] for r in logic)),
                authored_commonsense_accepted=dict(Counter(r['split'] for r in commonsense)),
                authored_commonsense_rejected=len(excluded_commonsense),
                authored_logic_candidates=dict(Counter(r['split'] for r in authored_logic())),
                assisted_source_choice_decisions=dict(Counter(r['task'] for r in accepted)),
                excluded_source_choice_questions=len(rejected))


if __name__ == '__main__':
    print(json.dumps(readiness(), indent=2))
