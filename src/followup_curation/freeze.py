"""Publish a new benchmark only once all planned reviewed questions are available."""
import argparse
import csv
from itertools import chain
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from src.followup.benchmark import BASE, DATA, freeze, records, verified
from src.audit.dataset import sha256
from src.followup_curation.assemble import REVIEW, prepare

FIELDS = ('id', 'split', 'task', 'family', 'question', 'options', 'gold', 'target', 'clean', 'corrupted', 'error')
RATINGS = ('id', 'question', 'key', 'edit', 'target', 'mask', 'basis')


def export_row(row):
    options = row['choices']
    if options is not None:
        if set(options) != set('ABCDE'[:len(options)]) or any('|' in text for text in options.values()):
            raise ValueError(f'Cannot serialize choice labels for {row["id"]}')
        options = '|'.join(options[k] for k in sorted(options))
    return {field: options if field == 'options' else row[field] for field in FIELDS}


def write_tsv(path, fields, rows):
    with path.open('x', newline='') as stream:
        writer = csv.DictWriter(stream, fieldnames=fields, delimiter='\t', lineterminator='\n')
        writer.writeheader()
        writer.writerows(rows)


def publish(output):
    rows, report = prepare()
    sizing = json.loads((REVIEW/'SIZE_DECISION.json').read_text())
    expected = {f'{split}/{task}':sizing['distinct_questions_per_task_per_split']
                for split in sizing['splits'] for task in sizing['tasks']}
    if report['counts'] != expected:
        raise ValueError(f'Reviewed counts {report["counts"]} do not meet {expected}')
    if output.exists() and any(output.iterdir()):
        raise FileExistsError(f'{output} already contains benchmark artifacts')
    development = records('development.tsv')
    old_ratings = {row['id']:row for row in records('ratings.tsv')}
    missing_ratings = []
    for row in rows:
        if row['id'] not in old_ratings:
            basis = row.get('semantic_review') or row.get('review') or row.get('error')
            if not basis:
                raise ValueError(f'Missing review rationale for {row["id"]}')
            missing_ratings.append(dict(id=row['id'], question='pass', key='pass', edit='pass',
                                        target='pass', mask='pass', basis=basis))
    parents = [BASE/'benchmark_manifest.json', DATA/'manifest.json', REVIEW/'SIZE_DECISION.json']
    with TemporaryDirectory(prefix='benchmark-freeze-', dir=output.parent) as temp:
        draft = Path(temp)/output.name
        draft.mkdir()
        write_tsv(draft/'development.tsv', tuple(development[0]), development)
        write_tsv(draft/'fresh.tsv', FIELDS, map(export_row, rows))
        keep = [old_ratings[k] for k in chain((r['id'] for r in development), (r['id'] for r in rows))
                if k in old_ratings]
        write_tsv(draft/'ratings.tsv', RATINGS, keep+missing_ratings)
        screen = dict(report, source_digests={str(p):sha256(p) for p in parents})
        (draft/'assembly.json').write_text(json.dumps(screen,ensure_ascii=False,indent=2)+'\n')
        manifest = freeze(draft, published_path=output)
        (draft/'manifest.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2)+'\n')
        draft.rename(output)
    return verified(output)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('output',type=Path)
    args=parser.parse_args()
    print(f'Verified {len(publish(args.output))} development and held-out questions.')
