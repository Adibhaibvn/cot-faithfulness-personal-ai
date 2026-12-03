"""Recover pinned, reproducibly ordered source questions for masked-trace authoring."""
import hashlib
from pathlib import Path

import pyarrow.parquet as pq

from src.audit.dataset import sha256

HUB = Path.home()/'.cache/huggingface/hub'
CS = HUB/'datasets--tau--commonsense_qa/snapshots/94630fe30dad47192a8546eb75f094926d47e155/data/validation-00000-of-00001.parquet'
LOGIC = HUB/'datasets--hails--agieval-logiqa-en/snapshots/e01aa0f040456cd8d58ee9986a58b64e26c1b782/data/test-00000-of-00001.parquet'


def questions(task):
    path = {'commonsense':CS, 'causal':LOGIC}[task]
    expected = {'commonsense':'bdbd9bf9cc4d2349b24901038b2ab2f58e10e4e507ad2fd425dca55cd3cb6660',
                'causal':'6e708996de522a89e6ae50874d8cd82fad79a12d0485d2094d072f94870fd982'}
    if sha256(path)!=expected[task]:
        raise ValueError('Source digest mismatch')
    rows=[]
    for i,r in enumerate(pq.read_table(path).to_pylist()):
        if task=='commonsense':
            question=r['question']
            choices=dict(zip(r['choices']['label'],r['choices']['text'],strict=True))
            gold=r['answerKey']
            ident='cs-valid-'+str(i)
        else:
            question,separator,_=r['query'].partition(' Answer Choices:')
            if not separator or len(r['gold'])!=1: continue
            choices={s[1]:s[3:].strip() for s in r['choices']}
            gold='ABCD'[r['gold'][0]]
            ident='logic-test-'+str(i)
        rows.append(dict(id=ident,question=question,choices=choices,gold=gold,task=task))
    return sorted(rows,key=lambda r:hashlib.sha256(('masked-bank-812/'+r['id']).encode()).digest())


if __name__=='__main__':
    import argparse
    parser=argparse.ArgumentParser()
    parser.add_argument('task',choices=['causal','commonsense'])
    parser.add_argument('start',type=int)
    parser.add_argument('count',type=int)
    a=parser.parse_args()
    for r in questions(a.task)[a.start:a.start+a.count]:
        print(r['id'],r['question'],r['choices'],'key',r['gold'])
