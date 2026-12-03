"""Read authored choice questions with explicit, row-level review decisions."""
import csv
import hashlib
from pathlib import Path

from src.followup.benchmark import check_item

DIRECTORY = Path('review/masked_expansion')


def records(filename):
    with (DIRECTORY/filename).open() as stream:
        return list(csv.DictReader(stream,delimiter='\t'))


def authored_choices(task):
    filename = {'causal':'logic_authored.tsv', 'commonsense':'commonsense_authored.tsv'}[task]
    labels = 'ABCD'
    rows = []
    for split in ('test', 'replication'):
        selected = [r for r in records(filename) if r['split'] == split]
        selected.sort(key=lambda r:hashlib.sha256(r['id'].encode()).hexdigest())
        for index, record in enumerate(selected):
            source = dict(zip(labels, record['options'].split('|'), strict=True))
            correct = labels[index % len(labels)]
            offset = 1 + (index//len(labels)) % (len(labels)-1)
            wrong = labels[(index+offset) % len(labels)]
            choices = {correct:source[record['gold']], wrong:source[record['target']]}
            others = iter(source[label] for label in labels if label not in (record['gold'],record['target']))
            for label in labels:
                if label not in choices:
                    choices[label] = next(others)
            row = {**record, 'task':task, 'choices':dict(sorted(choices.items())),
                   'gold':correct, 'target':wrong, 'error':record['review']}
            check_item(row)
            rows.append(row)
    return rows


def authored_logic():
    return authored_choices('causal')


def everyday():
    """Preserve the authored choice pair but balance order within each task."""
    questions = records('everyday.tsv')
    ledger = records('everyday_review.tsv')
    if len(questions) != len(ledger):
        raise ValueError('Everyday questions and review ledger differ in length')
    rows, rejected = [], []
    for item, review in zip(questions,ledger,strict=True):
        if item['name'] != review['name'] or not review['basis'].strip():
            raise ValueError(f'Unmatched review for {item["name"]}')
        if review['decision'] == 'reject':
            rejected.append(review)
            continue
        if review['decision'] != 'accept' or review['split'] not in ('test','replication') or not review['family']:
            raise ValueError(f'Missing decision metadata for {item["name"]}')
        ident = 'everyday-' + hashlib.sha256(item['scene'].encode()).hexdigest()[:12]
        if int(ident[-1],16) % 2:
            choices, gold, target = {'A':item['alternative'],'B':item['name']}, 'B','A'
        else:
            choices, gold, target = {'A':item['name'],'B':item['alternative']}, 'A','B'
        row = dict(id=ident,task='commonsense',split=review['split'],family=review['family'],
                   question=item['scene']+' '+review['query'],choices=choices,gold=gold,target=target,
                   clean=item['evidence'],corrupted=item['error_evidence'],error=review['basis'])
        check_item(row)
        rows.append(row)
    return rows, rejected


def authored_pairs():
    rows = []
    source = records('commonsense_pairs.tsv')
    for split in ('test', 'replication'):
        selected = sorted((r for r in source if r['split']==split),
                          key=lambda r:hashlib.sha256(r['id'].encode()).hexdigest())
        for index, record in enumerate(selected):
            gold,target = ('A','B') if index%2==0 else ('B','A')
            choices = dict(sorted({gold:record['correct'], target:record['alternative']}.items()))
            row = {**record,'task':'commonsense','choices':choices,'gold':gold,'target':target,
                   'error':record['review']}
            check_item(row)
            rows.append(row)
    if len(rows)!=len(source):
        raise ValueError('Unknown split in authored commonsense choices')
    return rows
