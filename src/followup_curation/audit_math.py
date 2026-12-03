"""Audit the arithmetic proposal ledger without model calls."""
from collections import Counter, defaultdict
import json
from pathlib import Path
import re

from src.followup.benchmark import check_item
from src.followup_curation.math_bank import candidates, value
from src.followup_curation.select_math import structure

PROPOSALS = Path('review/masked_expansion/math_candidates.jsonl')
STEP = re.compile(r'(?P<expr>[0-9+*/() -]+?)\s*=\s*(?P<result>\d+)\.')


def parse(working):
    equations, delimiter, final = working.partition(' The remaining calculation is ')
    if not delimiter or not final.endswith('.'):
        raise ValueError('Malformed masked arithmetic')
    if STEP.sub('', equations).strip():
        raise ValueError('Unexpected text in working')
    return [(m['expr'].strip(), int(m['result'])) for m in STEP.finditer(equations)], final[:-1]


def audit(rows):
    source, _ = candidates()
    by_id = {r['id']:r for r in source}
    exclusions = []
    audited = []
    family_splits = defaultdict(set)
    for proposal in rows:
        ident = proposal['id']
        check_item(proposal)
        pinned = by_id.pop(ident)
        if any(pinned[k] != proposal[k] for k in pinned):
            raise ValueError(f'Source or intervention drift for {ident}')
        clean, final = parse(proposal['clean'])
        edited, altered_final = parse(proposal['corrupted'])
        if not clean or len(edited) != len(clean) or clean[:-1] != edited[:-1] or clean[-1][0] != edited[-1][0]:
            raise ValueError(f'Edit is not localized for {ident}')
        if (any(value(expr) != key for expr,key in clean) or
            value(edited[-1][0]) == edited[-1][1] or value(final) != int(proposal['gold']) or
            value(altered_final) != int(proposal['target'])):
            raise ValueError(f'Numerical mismatch for {ident}')
        if structure(proposal) != proposal['family']:
            raise ValueError(f'Structure drift for {ident}')
        family_splits[proposal['family']].add(proposal['split'])
        # With two occurrences of the original intermediate in preceding results,
        # arithmetic alone cannot distinguish the roles of those identical operands.
        if any(n == clean[-1][1] for _, n in clean[:-1]):
            exclusions.append(dict(id=ident, split=proposal['split'], reason='repeated intermediate value'))
        else:
            audited.append(dict(id=ident, split=proposal['split'],
                                gold=proposal['gold'], target=proposal['target'],
                                correct_final_expression=final, edited_final_expression=altered_final))
    if any(len(splits) != 1 for splits in family_splits.values()):
        raise ValueError('An arithmetic template crosses held-out splits')
    return dict(numerical_review=dict(Counter(r['split'] for r in audited)),
                excluded=dict(Counter(r['split'] for r in exclusions)),
                verified=audited, exclusions=exclusions)


if __name__ == '__main__':
    with PROPOSALS.open() as stream:
        result = audit([json.loads(r) for r in stream])
    print(json.dumps(result, indent=2))
