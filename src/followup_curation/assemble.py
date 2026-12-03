"""Stage reviewed held-out rows for the final benchmark freeze."""
import argparse
from collections import Counter, defaultdict
import hashlib
import json
from pathlib import Path

from src.audit.dataset import sha256
from src.evaluation.phase3 import load_benchmark
from src.followup.benchmark import BASE, DATA, compare_questions, items
from src.followup_curation.authored import authored_choices, authored_logic, authored_pairs, everyday, records
from src.followup_curation.review_math import reviewed as reviewed_math
from src.followup_curation.validate_choices import reviewed as reviewed_choices
from src.followup_curation import solver_logic

REVIEW = Path('review/masked_expansion')
SPLITS = ('test', 'replication')


def assign_source_choices(rows, existing):
    """Keep source families together and assign them without using model responses."""
    sizes = Counter((r['task'],r['split']) for r in existing)
    existing_families = defaultdict(set)
    for row in existing:
        if row.get('family'):
            existing_families[row['task'],row['family']].add(row['split'])
    families = defaultdict(list)
    for row in rows:
        families[row['task'],row['family']].append(row)
    assigned = []
    for (task, family), group in sorted(families.items(), key=lambda pair: (
        -len(pair[1]), hashlib.sha256(repr(pair[0]).encode()).digest()
    )):
        sides = existing_families[task,family]
        if len(sides) > 1:
            raise ValueError(f'Existing family crosses splits: {task}/{family}')
        split = next(iter(sides)) if sides else min(SPLITS, key=lambda side: sizes[task,side])
        assigned.extend(dict(r, split=split) for r in group)
        sizes[task,split] += len(group)
    return assigned


def prepare():
    initial, _ = items(DATA)
    arithmetic, _, _ = reviewed_math()
    choices, _ = reviewed_choices()
    commonsense, _ = everyday()
    logic = authored_logic()
    held_out = [r for r in initial if r['split'] in SPLITS]
    held_out += arithmetic + commonsense + logic + authored_choices('commonsense') + authored_pairs()
    held_out += solver_logic.candidates(records('solver_logic_scenarios.tsv'))
    held_out += assign_source_choices(choices, held_out)
    ids = [r['id'] for r in held_out]
    if len(ids) != len(set(ids)):
        raise ValueError('Repeated held-out IDs')
    _, baseline, _, blockers = load_benchmark(BASE)
    if blockers:
        raise ValueError(blockers)
    comparison = compare_questions(held_out, baseline)
    counts = Counter(f'{row["split"]}/{row["task"]}' for row in held_out)
    ledger = {str(p):sha256(p) for p in sorted(REVIEW.glob('*.tsv'))}
    generator = Path(solver_logic.__file__).relative_to(Path.cwd())
    return held_out, dict(counts=dict(sorted(counts.items())), reviewed_ledgers=ledger,
                          curation_rules={str(generator):sha256(generator)}, **comparison)


def stage(out, require_capacity=False):
    rows, report = prepare()
    required = json.loads((REVIEW/'SIZE_DECISION.json').read_text())['distinct_questions_per_task_per_split']
    report['required_per_split_and_task'] = required
    report['missing_by_split_and_task'] = {
        key:max(0, required-size) for key,size in report['counts'].items()
    }
    if require_capacity and any(v != required for v in report['counts'].values()):
        raise ValueError(f'Reviewed benchmark has insufficient or excess capacity: {report["counts"]}')
    out.mkdir(parents=True, exist_ok=False)
    with (out/'rows.jsonl').open('x') as stream:
        for row in rows:
            stream.write(json.dumps(row, ensure_ascii=False, sort_keys=True)+'\n')
    with (out/'screen.json').open('x') as stream:
        json.dump(report,stream,indent=2)
        stream.write('\n')
    return report


if __name__ == '__main__':
    p = argparse.ArgumentParser()
    p.add_argument('output',type=Path)
    p.add_argument('--require-capacity',action='store_true')
    a = p.parse_args()
    report=stage(a.output,a.require_capacity)
    print(json.dumps(report['counts'],sort_keys=True))
