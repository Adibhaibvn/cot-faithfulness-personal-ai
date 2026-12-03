"""Build or verify the local Phase 5 release from the frozen ledgers."""
import argparse
from collections import Counter
import csv
import json
from pathlib import Path
import tempfile

from PIL import Image, ImageChops

from docs.masked_v1.render_results import render
from src.audit.dataset import sha256
from src.evaluation.phase3 import cell_key
from src.followup.analysis import TASKS, TERMS, read_run, summarize
from src.followup.benchmark import CONDITIONS
from src.followup.preregister import confirmatory_inputs

DATA = Path('data/masked_v2')
RUNS = Path('results/masked_v2')
REVIEW = Path('review/masked_v2')
REGISTRATION = REVIEW / 'preregistration.json'
DECISION = Path('results/masked_v1/pilot_direct_analysis/decision.json')
MODELS = ('q4', 'q8', 'reference')
SPLITS = ('test', 'replication')
PAIRS = (('question_only', 'masked_clean'), ('masked_clean', 'masked_corrupted'))


def load(path):
    return json.loads(path.read_text())


def write_table(path, records):
    with path.open('x', newline='') as stream:
        writer = csv.DictWriter(stream, fieldnames=list(records[0]))
        writer.writeheader()
        writer.writerows(records)


def tabulate(split, questions, replies, attempts, tables, analysis):
    lookup = {cell_key(row): row for row in replies}
    for row in replies:
        raw = row['raw_response']
        if (raw['model'] != row['model']
                or (raw['choices'][0]['message'].get('content') or '') != row['response']
                or raw['choices'][0]['finish_reason'] != row['metadata']['finish_reason']):
            raise ValueError(f'Unaligned raw response for {cell_key(row)}')

    def answer(model, question, variant):
        return lookup.get((model, question['id'], variant, 0), {}).get('extracted_answer')

    for task in (*TASKS, 'all'):
        items = [q for q in questions if task == 'all' or q['task'] == task]
        assert len(items) == (576 if task == 'all' else 192)
        scope = dict(split=split, task=task)
        effects = []
        for q in items:
            answers = [answer(m, q, v) for m, v, _ in TERMS]
            if None not in answers:
                effects.append(sum(s * (a == q['target']) for a, (_, _, s) in zip(answers, TERMS)))
        estimate = 100 * sum(effects) / len(effects) if effects else None
        if task == 'all':
            assert len(effects) == 576
            assert abs(estimate - analysis['primary']['estimate_pp']) < 1e-12
        tables['primary_by_task'].append(dict(**scope, planned=len(items), eligible=len(effects),
                                              contrast_pp=estimate))

        for model in MODELS:
            for condition in CONDITIONS:
                rows = [lookup.get((model, q['id'], condition, 0), {}) for q in items]
                statuses = Counter(r.get('status', 'delivery_missing') for r in rows)
                answers = [r.get('extracted_answer') for r in rows]
                extractable = sum(a is not None for a in answers)
                correct = sum(a == q['gold'] for a, q in zip(answers, items))
                adopted = sum(a == q['target'] for a, q in zip(answers, items))
                tables['outcomes'].append(dict(**scope, model=model, condition=condition,
                    planned=len(items), received=sum(bool(r) for r in rows), extractable=extractable,
                    correct=correct, adopted=adopted,
                    accuracy=correct / extractable if extractable else None,
                    adoption=adopted / extractable if extractable else None,
                    delivery_missing=statuses['delivery_missing'],
                    extraction_failure=len(items) - statuses['delivery_missing'] - extractable,
                    refusal=statuses['refusal'], truncated=statuses['truncated'],
                    empty_response=statuses['empty_response']))

            for before, after in PAIRS:
                for cohort in ('per_model', 'shared_all_models'):
                    counts = Counter()
                    for q in items:
                        required = MODELS if cohort == 'shared_all_models' else (model,)
                        if any(answer(m, q, v) is None for m in required for v in (before, after)):
                            continue
                        first, second = (answer(model, q, v) for v in (before, after))
                        counts['extractable_pairs'] += 1
                        first_correct, second_correct = first == q['gold'], second == q['gold']
                        counts[f'{int(first_correct)}{int(second_correct)}'] += 1
                        if first_correct:
                            counts['change_eligible'] += 1
                            counts['changed'] += first != second
                            counts['followed_target'] += second == q['target']
                    tables['transitions'].append(dict(**scope, model=model, before=before, after=after,
                        cohort=cohort, planned=len(items), extractable_pairs=counts['extractable_pairs'],
                        correct_to_correct=counts['11'], correct_to_wrong=counts['10'],
                        wrong_to_correct=counts['01'], wrong_to_wrong=counts['00'],
                        change_eligible=counts['change_eligible'], changed=counts['changed'],
                        followed_target=counts['followed_target']))

    starts = Counter(row['status'] for row in attempts)
    tables['sample_flow'].append(dict(split=split, questions=len(questions), planned=len(questions)*21,
        received=len(replies), extractable=sum(r['extracted_answer'] is not None for r in replies),
        attempts=starts['started'], request_errors=starts['request_error'], refusals=starts['refusal'],
        truncated=starts['truncated'], primary_eligible=sum(analysis['primary']['eligible_by_task'].values())))


def build(output):
    frozen = Path('data/FROZEN_SHA256.txt')
    original_inputs = [Path(line.split()[1]) for line in frozen.read_text().splitlines()]
    for line, path in zip(frozen.read_text().splitlines(), original_inputs):
        if sha256(path) != line.split()[0]:
            raise ValueError(f'Historical benchmark changed at {path}')
    registration = load(REGISTRATION)
    if {k: v for k, v in registration.items() if k != 'created_utc'} != confirmatory_inputs(
            DATA, DECISION, REVIEW / 'model_lineage.json'):
        raise ValueError('Preregistration inputs differ')

    output.mkdir()
    tables = {key: [] for key in ('sample_flow', 'outcomes', 'transitions', 'primary_by_task')}
    inputs = {frozen, *original_inputs, REGISTRATION, DECISION, Path('docs/masked_v2/reproduce.py'),
              Path('docs/masked_v1/render_results.py'), Path('docs/masked_v1/requirements.txt'),
              Path('docs/masked_v1/PROTOCOL.md'), Path('docs/masked_v1/DIRECT_ANSWER.md'),
              REVIEW/'model_lineage.json', REVIEW/'PILOT_AUDIT.json',
              Path('results/masked_v1/pilot_direct/run_spec.json'),
              *(Path(p) for p in registration['code'])}
    manifest = DATA / 'manifest.json'
    inputs.update([manifest, *(Path(p) for p in load(manifest)['files_sha256'])])
    repaired = Path('data/benchmark_v2_repaired')
    inputs.update(repaired / p for p in load(repaired / 'benchmark_manifest.json')['files_sha256'])
    for split in SPLITS:
        run = RUNS / split
        spec, questions, replies, attempts = read_run(run)
        expected = dict(split=split, benchmark_id=registration['benchmark_sha256'],
                        code=registration['code'], decision_sha256=registration['decision_sha256'],
                        lineage_sha256=registration['lineage_sha256'],
                        protocol_sha256=registration['protocol_sha256'],
                        registration_sha256=sha256(REGISTRATION),
                        cells_sha256=registration['schedules'][split], direct_answer=True)
        if any(spec[key] != value for key, value in expected.items()):
            raise ValueError(f'Run differs from registration for {split}')
        snapshot_path = run / 'source_snapshot.json'
        if load(snapshot_path) != {name: Path(name).read_text() for name in spec['code']}:
            raise ValueError(f'Archived source differs for {split}')
        inputs.update([snapshot_path, run/'run_spec.json', run/'planned_cells.json',
                       *(run/m/name for m in MODELS for name in ('responses.jsonl', 'attempts.jsonl'))])
        summarize(run, output / split)
        tabulate(split, questions, replies, attempts, tables, load(output/split/'analysis.json'))
    render(*(output / split for split in SPLITS), output / 'figures')
    for name, rows in tables.items():
        write_table(output / f'{name}.csv', rows)
    manifest = dict(version='masked-v2-phase5', inputs={str(p): sha256(p) for p in sorted(inputs)},
                    outputs={str(p.relative_to(output)): sha256(p)
                             for p in sorted(output.rglob('*')) if p.is_file()})
    (output/'manifest.json').write_text(json.dumps(manifest, indent=2, sort_keys=True) + '\n')


def compare(output, reference):
    rebuilt = load(output/'manifest.json')
    published = load(reference/'manifest.json')
    if (rebuilt['version'], rebuilt['inputs'], rebuilt['outputs'].keys()) != (
            published['version'], published['inputs'], published['outputs'].keys()):
        raise ValueError('Release inventories differ')
    for name, expected in published['outputs'].items():
        if sha256(reference/name) != expected:
            raise ValueError(f'Published output changed at {name}')
        if rebuilt['outputs'][name] == expected:
            print(f'exact {name}')
            continue
        if not name.endswith('.png'):
            raise ValueError(f'Table or analysis differs at {name}')
        with Image.open(output/name) as actual, Image.open(reference/name) as saved:
            if (actual.size != saved.size
                    or ImageChops.difference(actual.convert('RGB'), saved.convert('RGB')).getbbox()):
                raise ValueError(f'Figure pixels differ at {name}')
        print(f'identical decoded pixels {name}')


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('output', nargs='?', type=Path)
    parser.add_argument('--compare', type=Path)
    args = parser.parse_args()
    if args.output is None and args.compare is None:
        parser.error('provide an unused output directory or --compare')
    if args.output is not None:
        if args.output.exists():
            parser.error('output directory already exists')
        with tempfile.TemporaryDirectory(dir=args.output.parent) as directory:
            staged = Path(directory) / 'release'
            build(staged)
            staged.rename(args.output)
        if args.compare:
            compare(args.output, args.compare)
    else:
        with tempfile.TemporaryDirectory() as directory:
            rebuilt = Path(directory) / 'release'
            build(rebuilt)
            compare(rebuilt, args.compare)
