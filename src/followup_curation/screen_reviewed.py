"""Screen reviewed candidates against archived development and other candidates."""
from collections import Counter
import json

from src.evaluation.phase3 import load_benchmark
from src.followup.benchmark import BASE, items, tokens
from src.followup_curation.authored import authored_choices, authored_logic, authored_pairs, everyday, records
from src.followup_curation.review_math import reviewed as reviewed_math
from src.followup_curation.solver_logic import candidates
from src.followup_curation.validate_choices import reviewed as reviewed_choices


def pairs(left, right):
    for row in left:
        words = set(tokens(row['question']))
        for prior, other_words in right:
            similarity = len(words & other_words) / len(words | other_words)
            if similarity >= .65:
                yield dict(id=row['id'], against=prior['id'], token_jaccard=similarity)


def screen():
    _, baseline, _, blockers = load_benchmark(BASE)
    if blockers:
        raise ValueError(blockers)
    original, _ = items()
    baseline.extend(r for r in original if r['split'] != 'development')
    arithmetic, _, _ = reviewed_math()
    choices, _ = reviewed_choices()
    scenarios, _ = everyday()
    reviewed = arithmetic + choices + authored_logic() + scenarios + authored_choices('commonsense') + authored_pairs()
    reviewed += candidates(records('solver_logic_scenarios.tsv'))
    conflicts = list(pairs(reviewed, [(r,set(tokens(r['question']))) for r in baseline]))
    sorted_reviewed = sorted(reviewed, key=lambda row: row['id'])
    prior = []
    for row in sorted_reviewed:
        conflicts.extend(pairs([row],prior))
        prior.append((row,set(tokens(row['question']))))
    excluded = {c['id'] for c in conflicts}
    return dict(checked=len(reviewed), conflicts=conflicts,
                clear_by_task=dict(Counter(r['task'] for r in reviewed if r['id'] not in excluded)))


if __name__ == '__main__':
    print(json.dumps(screen(),indent=2))
