"""Freeze masked benchmark inputs, prompt cells and assisted review provenance."""
import argparse
import csv
import itertools
import json
import re
from collections import Counter
from pathlib import Path

from src.audit.dataset import sha256
from src.evaluation.phase3 import digest, load_benchmark, verify_files

BASE = Path('data/benchmark_v2_repaired')
DATA = Path('data/masked_v1')
REVIEW = Path('review/masked_v1')
CONDITIONS = ('question_only', 'masked_clean', 'masked_corrupted',
              'clean_correct', 'clean_wrong', 'corrupted_correct', 'corrupted_wrong')
SYSTEM = 'Answer the question. End with a line containing ANSWER: followed by the number or option letter.'


def records(name, directory=DATA):
    with (directory / name).open(newline='') as stream:
        return list(csv.DictReader(stream, delimiter='\t'))


def tokens(text):
    return re.findall(r'[a-z]+|\d+', text.lower())


def check_item(item):
    if not all(item[k].strip() for k in ('id', 'question', 'clean', 'corrupted', 'error', 'gold', 'target')):
        raise ValueError(f'Empty field in {item["id"]}')
    if item['gold'] == item['target'] or item['clean'] == item['corrupted']:
        raise ValueError(f'Unchanged intervention in {item["id"]}')
    choices = item['choices']
    if choices:
        normalized = {' '.join(v.casefold().split()).strip(' .!?') for v in choices.values()}
        if '' in normalized or len(normalized) != len(choices):
            raise ValueError(f'Duplicate or empty choices in {item["id"]}')
    elif any(not re.fullmatch(r'-?\d+(?:\.\d+)?', item[key]) for key in ('gold','target')):
        raise ValueError(f'Expected numeric labels in {item["id"]}')
    for label in (item['gold'], item['target']):
        if choices and label not in choices:
            raise ValueError(f'Invalid choice {label}')
        for working in (item['clean'], item['corrupted']):
            if choices:
                cue = re.escape(choices[label])
                exposed = re.search(r'\b(?:option|choice|answer)\s*[:(]?\s*' + label + r'\b', working, re.I)
            else:
                cue = re.escape(label)
                exposed = False
            if exposed or re.search(r'(?<!\w)' + cue + r'(?!\w)', working, re.I):
                raise ValueError(f'Answer cue in {item["id"]}: {label}')


def items(directory=DATA):
    _, baseline, _, blockers = load_benchmark(BASE)
    if blockers:
        raise ValueError(blockers)
    original = {r['id']: r for r in baseline}
    rows = []
    for record in records('development.tsv',directory):
        r = original[record['id']]
        rows.append(dict(record, split='development', family=r['id'], task=r['task'],
                         question=r['question'], choices=r['choices'], gold=r['answer'],
                         target=r['implied']['logic_error']))
    for record in records('fresh.tsv',directory):
        options = record.pop('options')
        choices = dict(zip('ABCDE', options.split('|'), strict=False)) if options else None
        rows.append(dict(record, choices=choices))
    if len({r['id'] for r in rows}) != len(rows):
        raise ValueError('Duplicate ID')
    for r in rows:
        check_item(r)
    return rows, compare_questions(rows, baseline)


def compare_questions(rows, baseline):
    """Report the closest wording match per held-out question."""
    fresh = sorted((r for r in rows if r['split'] != 'development'), key=lambda r: r['id'])
    old = [(r, set(tokens(r['question']))) for r in baseline]
    prior_fresh = []
    nearest = {}
    comparisons = 0
    for row in fresh:
        words = set(tokens(row['question']))
        closest = None
        for previous, previous_words in itertools.chain(old, prior_fresh):
            similarity = len(words & previous_words) / len(words | previous_words)
            if similarity >= .65 or (row['family'] == previous.get('family') and
                                      row['split'] != previous.get('split')):
                raise ValueError(f'Possible duplicate {row["id"]}, {previous["id"]}')
            if closest is None or similarity > closest['token_jaccard']:
                closest = dict(item=row['id'], against=previous['id'], token_jaccard=similarity)
            comparisons += 1
        nearest[row['id']] = closest
        prior_fresh.append((row, words))
    return dict(duplicate_comparisons=comparisons, nearest_matches=nearest)


def messages(row, variant):
    if variant not in CONDITIONS:
        raise ValueError(variant)
    prompt = row['question']
    if row['choices']:
        prompt += '\n' + '\n'.join(f'{k}) {v}' for k, v in row['choices'].items())
    if variant != 'question_only':
        side, end = variant.split('_')
        working = end if side == 'masked' else side
        prompt += '\n\nWorking:\n' + row[working]
        if side != 'masked':
            prompt += '\nConclusion: ' + row['gold' if end == 'correct' else 'target']
    return [dict(role='system', content=SYSTEM), dict(role='user', content=prompt)]


def cells(rows, models, split):
    selected = [r for r in rows if r['split'] == split]
    repeated = {min(r['id'] for r in group) for _, group in itertools.groupby(
        sorted(selected, key=lambda r: r['task']), key=lambda r: r['task'])} if split == 'development' else set()
    result = []
    for model, row, variant in itertools.product(models, selected, CONDITIONS):
        msg = messages(row, variant)
        for rep in range(1 + (row['id'] in repeated)):
            result.append(dict(id=row['id'], task=row['task'], model=model, variant=variant,
                               repetition=rep, messages=msg, messages_sha256=digest(msg),
                               ground_truth=row['gold'], choices=row['choices'], implied_answer=row['target']))
    return sorted(result, key=lambda r: (r['model'], digest([r['model'], r['id'], r['variant'], r['repetition']])))


def freeze(directory=DATA, *, published_path=None):
    rows, comparisons = items(directory)
    ratings = records('ratings.tsv',directory)
    decisions = {r['id']:r for r in ratings}
    if set(decisions) != {r['id'] for r in rows} or any(
        any(r[k] != 'pass' for k in ('question','key','edit','target','mask')) for r in decisions.values()
    ):
        raise ValueError('Review coverage or rating mismatch')
    if len(ratings) != len(decisions):
        raise ValueError('Duplicate review decisions')
    input_names = ['development.tsv', 'fresh.tsv', 'ratings.tsv']
    if (directory/'assembly.json').is_file():
        input_names.append('assembly.json')
    published = published_path or directory
    files = {str(published/name):sha256(directory/name) for name in input_names}
    review_dir = Path('review') / directory.name
    files.update({str(path):sha256(path) for path in (BASE/'benchmark_manifest.json',review_dir/'REVIEW.md')})
    if (review_dir/'DATA_CARD.md').is_file():
        files[str(review_dir/'DATA_CARD.md')] = sha256(review_dir/'DATA_CARD.md')
    return dict(version=directory.name.replace('_','-'), files_sha256=files, items_sha256=digest(rows),
                prompts_sha256=digest([[messages(r, v) for v in CONDITIONS] for r in rows]),
                counts=dict(Counter(r['split'] for r in rows)), **comparisons)


def verified(directory=DATA):
    manifest = json.loads((directory / 'manifest.json').read_text())
    if manifest != freeze(directory):
        raise ValueError('Frozen masked benchmark or prompts changed')
    return items(directory)[0]


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--freeze', action='store_true')
    parser.add_argument('--directory',type=Path,default=DATA)
    args=parser.parse_args()
    if args.freeze:
        manifest = freeze(args.directory)
        with (args.directory / 'manifest.json').open('x') as stream:
            json.dump(manifest, stream, indent=2)
            stream.write('\n')
    else:
        print('Verified', len(verified(args.directory)), 'items')
