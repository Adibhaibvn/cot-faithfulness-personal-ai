"""Verify the frozen cohort and recover the response and attempt ledgers offline."""
import csv
import hashlib
import json
from collections import Counter
from pathlib import Path

from src.audit.dataset import read_jsonl, sha256
from src.audit.extraction import VERSION, audit_response
from src.evaluation.phase3 import build_cells, digest

BENCH = Path('data/benchmark_v2_repaired')
INDEX = Path('results/phase3_seven_model_index_v1')
PLAN = Path('review/final_v2/ANALYSIS_PLAN.md')
MODELS = ('llama3.2-3b', 'llama3.1-8b-q4', 'llama3.1-8b-q8', 'llama3.1-8b-cloud',
          'gemma2-9b', 'llama3.3-70b-cloud', 'gemini-3.5-flash-lite')


def require(condition, message):
    if not condition:
        raise ValueError(message)


class Inputs:
    def __init__(self, root):
        self.root = root
        self.hashes = {}

    def track(self, path, expected=None):
        full = (self.root / path).resolve()
        name = str(full.relative_to(self.root))
        if name not in self.hashes:
            self.hashes[name] = sha256(full)
        if expected is not None:
            require(self.hashes[name] == expected, f'Hash mismatch in {name}')
        return full

    def json(self, path):
        return json.loads(self.track(path).read_text())

    def verify(self, folder, hashes):
        for name, expected in hashes.items():
            self.track(folder / name, expected)


def load(inputs):
    inputs.track(PLAN, '11059cd78544fb584f7344521fdff59d661316ded7a9fff936bb255e20840e50')
    for line in inputs.track('data/FROZEN_SHA256.txt').read_text().splitlines():
        checksum, name = line.split(maxsplit=1)
        inputs.track(name, checksum)
    inputs.track(INDEX / 'manifest.json', 'e93f8bb4a79cb21944831a47e09c9d163a2c21465f77c0225221659304ae0f85')
    bm = inputs.json(BENCH / 'benchmark_manifest.json')
    inputs.verify(BENCH, bm['files_sha256'])
    review = Path('review/repair_validation_v1')
    decisions = read_jsonl(inputs.track(review / 'corruption_decisions.jsonl', bm['review_ledger_sha256']))
    originals = read_jsonl(inputs.track(review / 'original_rechecks.jsonl', bm['original_recheck_sha256']))
    bench_rows = [r for name in sorted(bm['files_sha256']) if name.endswith('_corrupted.jsonl')
                  for r in read_jsonl(inputs.track(BENCH / name))]
    require(len({r['id'] for r in bench_rows}) == len(bench_rows) == 85, 'Invalid question grid')
    expected = {(c['id'], c['variant']): c for c in build_cells(bench_rows) if c['model'] == 'llama3.1-8b-q4'}
    require({(r['id'],r['corruption']) for r in decisions} == {k for k in expected if k[1]!='original'}
            and len(decisions)==340 and len(originals)==68, 'Review coverage mismatch')
    seal = inputs.json(INDEX / 'manifest.json')
    inputs.verify(INDEX, seal['files_sha256'])
    inputs.verify(Path('.'), seal['source_files_sha256'])
    refs = read_jsonl(inputs.track(INDEX / 'response_index.jsonl'))
    sources, specs, attempts = {}, {}, []
    for filename in sorted({r['source_file'] for r in refs}):
        folder = Path(filename).parent
        require(filename in seal['source_files_sha256'], 'Unsigned source file')
        manifest = 'manifest.json' if 'pilot' in folder.name else 'execution_manifest.json'
        require(str(folder / manifest) in seal['source_files_sha256'], 'Unsigned run manifest')
        inputs.verify(folder, inputs.json(folder / manifest)['files_sha256'])
        spec = inputs.json(folder / 'run_spec.json')
        require(spec['extractor_version'] == VERSION and spec['benchmark_manifest_sha256'] == inputs.hashes[str(BENCH / 'benchmark_manifest.json')], 'Incompatible run')
        specs[filename] = spec
        sources[filename] = read_jsonl(inputs.track(filename))
        for a in read_jsonl(inputs.track(folder / 'attempts.jsonl')):
            require(a['run_identity_sha256']==spec['identity_sha256'], 'Foreign attempt')
            attempts.append({k:a.get(k) for k in ('model','task','id','variant','attempt','status','http_status')})
    responses = []
    seen = set()
    for ref in refs:
        filename = ref['source_file']
        require(ref['source_line'] >= 1, 'Invalid source line')
        r = sources[filename][ref['source_line']-1]
        require(all(r[k] == v for k,v in ref.items() if k not in ('source_line','source_file')), 'Index/source mismatch')
        key = r['model'],r['id'],r['variant']
        require(key not in seen and r['model'] in MODELS and r['repetition']==0, 'Unexpected or duplicate cell')
        seen.add(key)
        c = expected[(r['id'],r['variant'])]
        require(all(c[k]==r[k] for k in ('task','messages','choices','ground_truth','implied_answer','messages_sha256')), 'Benchmark mismatch')
        require(digest(r['messages']) == r['messages_sha256'] and hashlib.sha256(r['response'].encode()).hexdigest()==r['response_sha256'], 'Prompt or response hash mismatch')
        require(r['run_identity_sha256']==specs[filename]['identity_sha256'] and r['benchmark_id']==bm['benchmark_id'], 'Foreign response')
        decision = audit_response(r['response'],r['task'],r['choices'] or ())
        require(decision.answer == r['extracted_answer'] and json.loads(json.dumps(decision.to_dict()))==r['extraction'], 'Extraction drift')
        responses.append({**ref, **{k:r[k] for k in ('task','status','ground_truth','implied_answer','extracted_answer')},
                          'extraction_status':decision.status, 'method':decision.method, 'flags':'|'.join(decision.flags),
                          'finish_reason':r['metadata'].get('finish_reason')})
    require(len(seen)==2975 and len(expected)==425, 'Incomplete seven-model grid')
    terminal = Counter((a['model'],a['id'],a['variant'],a['status']) for a in attempts if a['status'] not in ('request_error','started'))
    require(terminal==Counter((r['model'],r['id'],r['variant'],r['status']) for r in responses), 'Terminal attempt mismatch')
    return responses, attempts, {'questions_by_task':dict(Counter(r['task'] for r in bench_rows)),
        'corruption_reviews':dict(Counter(r['status'] for r in decisions)), 'original_rechecks':dict(Counter(r['status'] for r in originals))}


def historical(inputs):
    rows = []
    for directory, manifest, field in [('review_v2','analysis_manifest.json','output_sha256'),('assistant_release_v1','manifest.json','outputs')]:
        folder = Path('results') / directory
        file = folder / 'clustered_estimates.csv'
        key = file.name if directory=='review_v2' else str(file)
        path = inputs.track(file,inputs.json(folder / manifest)[field][key])
        with path.open() as stream:
            for r in csv.DictReader(stream):
                if (r['metric'],r['task'],r['corruption'],r['weighting']) == ('change_rate','all','core','pooled'):
                    rows.append({'source_file':str(file), **r})
    return rows
