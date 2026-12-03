"""Reconcile assisted decisions with the pinned source and check both masked texts."""
from collections import Counter
import csv
from pathlib import Path

from src.followup.benchmark import check_item
from src.followup_curation.choice_bank import questions

FILE=Path('review/masked_expansion/choice_candidates.tsv')


def reviewed():
    source={r['id']:r for t in ('causal','commonsense') for r in questions(t)}
    seen=set()
    accepted=[]
    excluded=[]
    with FILE.open() as stream:
        for decision in csv.DictReader(stream,delimiter='\t'):
            ident=decision['id']
            if ident in seen or not decision['review'].strip():
                raise ValueError(f'Duplicate or unexplained decision {ident}')
            seen.add(ident)
            row=source[ident]
            if decision['decision']=='reject':
                excluded.append(decision)
                continue
            if decision['decision']!='accept' or not decision['family'].strip():
                raise ValueError(f'Incomplete decision {ident}')
            item=dict(row,**{k:decision[k] for k in ('family','target','clean','corrupted')},error=decision['review'])
            check_item(item)
            accepted.append(item)
    return accepted,excluded


if __name__=='__main__':
    selected,rejections=reviewed()
    print(dict(Counter(r['task'] for r in selected)), 'accepted;',len(rejections),'excluded')
