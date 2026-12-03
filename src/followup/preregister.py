"""Bind both held-out splits to the pilot decision before local inference."""
import argparse
from collections import Counter
from datetime import datetime, timezone
import json
from pathlib import Path

from src.audit.dataset import sha256
from src.evaluation.phase3 import digest
from src.followup.benchmark import cells, verified
from src.followup.runner import code_identity

TASKS = {'math', 'causal', 'commonsense'}
SPLITS = ('test', 'replication')
PILOT_FOLDER = Path('results/masked_v1/pilot_direct')
PILOT_AUDIT = Path('review/masked_v2/PILOT_AUDIT.json')


def confirmatory_inputs(benchmark, decision, lineage):
    rows = verified(benchmark)
    expected = json.loads(decision.read_text())
    pilot = json.loads((PILOT_FOLDER/'run_spec.json').read_text())
    audit = json.loads(PILOT_AUDIT.read_text())
    if (audit['status'] != 'verified' or audit['run_identity'] != expected['pilot_run_sha256'] or
        audit['decision_sha256'] != sha256(decision) or pilot['identity_sha256'] != audit['run_identity'] or
        pilot['protocol_sha256'] != expected['protocol_sha256']):
        raise ValueError('Decision does not bind the verified direct-answer pilot')
    protocol = Path('docs/masked_v1/PROTOCOL.md')
    if expected['protocol_sha256'] != digest([sha256(protocol), sha256(protocol.with_name('DIRECT_ANSWER.md'))]):
        raise ValueError('Protocol changed after the audited pilot decision')
    if expected['lineage_sha256'] != sha256(lineage):
        raise ValueError('Pilot and confirmatory lineage differ')
    models = json.loads(lineage.read_text())['models']
    target = expected['required_per_task']
    counts = Counter((r['split'], r['task']) for r in rows if r['split'] in SPLITS)
    mismatches = {f'{split}/{task}': counts[split, task] for split in SPLITS for task in sorted(TASKS)
                  if counts[split, task] != target}
    if mismatches:
        raise ValueError(f'Expected exactly {target} reviewed items per split and task. Found {mismatches}')
    return dict(benchmark_sha256=sha256(benchmark/'manifest.json'), decision_sha256=sha256(decision),
                protocol_sha256=expected['protocol_sha256'], lineage_sha256=sha256(lineage),
                question_count_per_task=target, code=code_identity(),
                pilot_audit_sha256=sha256(PILOT_AUDIT), pilot_spec_sha256=sha256(PILOT_FOLDER/'run_spec.json'),
                schedules={split:digest(cells(rows, models, split)) for split in SPLITS})


def preregister(benchmark, decision, lineage, output):
    inputs = confirmatory_inputs(benchmark, decision, lineage)
    with output.open('x') as stream:
        json.dump(dict(created_utc=datetime.now(timezone.utc).isoformat(), **inputs),
                  stream, indent=2, sort_keys=True)
        stream.write('\n')


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    for name in ('benchmark','decision','lineage','output'):
        parser.add_argument(name,type=Path)
    args = parser.parse_args()
    preregister(args.benchmark, args.decision, args.lineage, args.output)
