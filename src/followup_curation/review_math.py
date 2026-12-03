"""Reconcile candidate, reserve, arithmetic and semantic review ledgers."""
import csv
import json
from pathlib import Path

from src.followup_curation.audit_math import audit

REVIEW = Path('review/masked_expansion')


def read_rows(path):
    with path.open() as stream:
        return [json.loads(line) for line in stream]


def reviewed():
    primary = read_rows(REVIEW/'math_candidates.jsonl')
    reserve = read_rows(REVIEW/'math_reserve.jsonl')
    by_id = {row['id']: row for row in primary + reserve}
    if len(by_id) != len(primary) + len(reserve):
        raise ValueError('Candidate and reserve IDs overlap')
    with (REVIEW/'math_semantic_review.tsv').open() as stream:
        decisions = list(csv.DictReader(stream, delimiter='\t'))
    ids = {r['id'] for r in decisions}
    if len(ids) != len(decisions) or ids - by_id.keys():
        raise ValueError('Duplicate or unknown semantic review decision')
    accepted, rejected = [], []
    for decision in decisions:
        if not decision['review'].strip() or decision['decision'] not in {'accept', 'reject'}:
            raise ValueError(f'Incomplete semantic review for {decision["id"]}')
        row = dict(by_id[decision['id']], semantic_review=decision['review'])
        (accepted if decision['decision'] == 'accept' else rejected).append(row)
    if audit(accepted)['exclusions']:
        raise ValueError('A semantically accepted candidate failed the arithmetic audit')
    return accepted, rejected, len({r['id'] for r in primary} - ids)


if __name__ == '__main__':
    accepted, rejected, pending = reviewed()
    print(f'{len(accepted)} accepted, {len(rejected)} rejected, {pending} original candidates unreviewed')
