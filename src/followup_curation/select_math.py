"""Assign eligible held-out math candidates by disjoint equation structures."""
from collections import defaultdict
import hashlib
import json
from pathlib import Path
import re

from src.followup.benchmark import BASE, records, tokens
from src.followup_curation.math_bank import candidates, REVISION, SOURCE_SHA

OUT=Path('review/masked_expansion')


def structure(r):
    steps=r['clean'].split('The remaining calculation is ')
    return re.sub(r'\d+','n',steps[0]).strip()+' | '+re.sub(r'\d+','n',steps[1])


def select():
    bank,source_excluded=candidates()
    prior=[json.loads(l)['question'] for p in BASE.glob('*_originals.jsonl') for l in p.read_text().splitlines()]
    prior+= [r['question'] for r in records('fresh.tsv')]
    seen=[set(tokens(q)) for q in prior]
    families=defaultdict(list)
    excluded=[]
    ambiguous=[]
    for r in bank:
        values = re.findall(r'= (\d+)\.', r['clean'].split('The remaining calculation is ')[0])
        if values[-1] in values[:-1]:
            ambiguous.append([r['id'], 'repeated intermediate value'])
            continue
        words=set(tokens(r['question']))
        if max(len(words&s)/len(words|s) for s in seen)>=.65:
            excluded.append([r['id'],'near duplicate'])
            continue
        seen.append(words)
        families[structure(r)].append(r)
    # Keep every instance of an equation template on one side of the split.
    sets={'test':[],'replication':[]}
    for family,rows in sorted(families.items(),key=lambda p:(-len(p[1]),p[0])):
        split=min(sets,key=lambda k:len(sets[k]))
        sets[split].extend(dict(r,split=split,family=family) for r in rows)
    chosen=[]
    reserve=[]
    for split,rows in sets.items():
        if len(rows)<189:
            raise ValueError('Insufficient unique math items')
        ordered = sorted(rows, key=lambda r:hashlib.sha256(('sample/'+r['id']).encode()).digest())
        chosen.extend(ordered[:189])
        reserve.extend(ordered[189:])
    metadata=dict(source='openai/gsm8k',revision=REVISION,file_sha256=SOURCE_SHA,
                  eligible_by_split={s:len(rows) for s,rows in sets.items()},
                  initial_failures=source_excluded,near_duplicates=excluded,ambiguous_intermediates=ambiguous)
    return chosen,reserve,metadata


if __name__=='__main__':
    chosen,reserve,metadata=select()
    (OUT/'math_candidates.jsonl').write_text(''.join(json.dumps(r,ensure_ascii=False)+'\n' for r in chosen))
    (OUT/'math_reserve.jsonl').write_text(''.join(json.dumps(r,ensure_ascii=False)+'\n' for r in reserve))
    (OUT/'math_sampling.json').write_text(json.dumps(metadata,indent=2)+'\n')
    print('Selected',len(chosen),'candidates for review')
