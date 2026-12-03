"""Run the masked experiment in a locally managed llama.cpp server."""
import argparse
from contextlib import contextmanager
import fcntl
import json
import hashlib
from pathlib import Path
import platform
import socket
import subprocess
import time

import requests

from src.audit.dataset import sha256
from src.audit.extraction import VERSION
from src.evaluation.phase3 import cell_key, digest, execute_cells, read_optional
from src.followup.benchmark import DATA, cells, verified


def code_identity():
    files = [*Path('src/followup').glob('*.py'), Path('src/evaluation/phase3.py'), Path('src/evaluation/extraction.py'),
             Path('src/audit/extraction.py'), Path('src/audit/dataset.py'), Path('src/common.py')]
    return {str(p):sha256(p) for p in sorted(files)}


@contextmanager
def local_server(engine, weights, model, log, direct_answer=False):
    with socket.socket() as sock:
        sock.bind(('127.0.0.1', 0))
        port = sock.getsockname()[1]
    args = [str(engine), '-m', str(weights), '--alias', model, '--host', '127.0.0.1', '--port', str(port),
            '-c', '4096', '-np', '1', '-ctk', 'f16', '-ctv', 'f16', '-ngl', 'all', '--jinja']
    url = f'http://127.0.0.1:{port}'
    with log.open('ab') as stream, requests.Session() as session:
        session.trust_env = False
        proc = subprocess.Popen(args, stdout=stream, stderr=subprocess.STDOUT)
        try:
            for _ in range(300):
                if proc.poll() is not None:
                    raise RuntimeError(f'Server stopped during startup. See {log}')
                try:
                    if session.get(url+'/health', timeout=1).ok:
                        break
                except requests.ConnectionError:
                    pass
                time.sleep(1)
            else:
                raise RuntimeError('Local server startup timed out')
            props = session.get(url+'/props', timeout=10)
            props.raise_for_status()
            template = props.json().get('chat_template')
            if not template:
                raise ValueError('Missing runtime template')
            def call(cell):
                payload = dict(model=model, messages=cell['messages'], temperature=0, seed=0,
                               max_tokens=512, cache_prompt=False, stream=False)
                if direct_answer:
                    if cell['choices']:
                        rule = '[' + ''.join(sorted(cell['choices'])) + ']'
                    else:
                        rule = '"-"? [0-9]+ ("." [0-9]+)?'
                    payload['grammar'] = 'root ::= "ANSWER: " ' + rule
                result = session.post(url+'/v1/chat/completions', json=payload, timeout=240)
                result.raise_for_status()
                raw = result.json()
                choice = raw['choices'][0]
                return choice['message'].get('content') or '', dict(
                    provider='local-llama.cpp', returned_model_id=raw['model'], usage=raw.get('usage'),
                    finish_reason=choice['finish_reason'], configuration_mismatch=raw['model']!=model), raw
            yield call, digest(template)
        finally:
            proc.terminate()
            try:
                proc.wait(timeout=10)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait()


def bind(path, data):
    encoded = json.dumps(data, sort_keys=True, indent=2)+'\n'
    if path.exists():
        if path.read_text() != encoded:
            raise ValueError(f'Run identity changed in {path}')
    else:
        with path.open('x') as stream:
            stream.write(encoded)


def validate_cache(out, planned, identity):
    expected = {cell_key(c):c for c in planned}
    seen = set()
    for r in read_optional(out/'responses.jsonl'):
        key = cell_key(r)
        if key in seen or key not in expected or r['run_identity_sha256'] != identity:
            raise ValueError('Unexpected cached response')
        if any(r[k] != v for k,v in expected[key].items()) or r['response_sha256'] != hashlib.sha256(r['response'].encode()).hexdigest():
            raise ValueError('Corrupt cached response')
        if r['status'] == 'configuration_mismatch':
            raise ValueError('Run includes a different model identity')
        seen.add(key)
    for r in read_optional(out/'attempts.jsonl'):
        if cell_key(r) not in expected or r['run_identity_sha256'] != identity:
            raise ValueError('Foreign cached attempt')
    return seen


def run(weights, out, split, decision=None, direct_answer=False, benchmark=DATA, registration=None):
    protocol = Path('docs/masked_v1/PROTOCOL.md')
    protocol_hash = digest([sha256(protocol), sha256(protocol.with_name('DIRECT_ANSWER.md'))]) if direct_answer else sha256(protocol)
    rows = verified(benchmark)
    lineage = json.loads((weights/'lineage.json').read_text())
    engine = Path(lineage['engine'])
    if sha256(engine) != lineage['engine_sha256']:
        raise ValueError('Engine changed')
    models = lineage['models']
    if set(models) != {'q4','q8','reference'}:
        raise ValueError('Incomplete matched model set')
    planned = cells(rows, models, split)
    if split != 'development':
        if not decision:
            raise ValueError('A pilot sample-size decision is required')
        sizing = json.loads(decision.read_text())
        if (sizing['lineage_sha256'] != sha256(weights/'lineage.json') or
            sizing['protocol_sha256'] != protocol_hash):
            raise ValueError('Pilot lineage or protocol mismatch')
        from src.followup.preregister import confirmatory_inputs
        if registration is None:
            raise ValueError('A preregistration binding both held-out splits is required')
        bound = json.loads(registration.read_text())
        if not bound.pop('created_utc', None) or bound != confirmatory_inputs(
            benchmark, decision, weights/'lineage.json'
        ):
            raise ValueError('Held-out inputs differ from the preregistration')
    revision = subprocess.check_output(['git','rev-parse','HEAD'],text=True).strip()
    hardware = subprocess.check_output(['sysctl','-n','machdep.cpu.brand_string','hw.memsize'],text=True).splitlines()
    libraries = {p.name:sha256(p) for p in sorted(engine.parent.glob('*.dylib')) if not p.is_symlink()}
    spec = dict(revision=revision,hardware_details=hardware,runtime_libraries=libraries,run_id=out.name, split=split, benchmark_path=str(benchmark), benchmark_id=sha256(benchmark/'manifest.json'),
                protocol_sha256=protocol_hash, direct_answer=direct_answer,
                decision_sha256=sha256(decision) if decision else None,
                registration_sha256=sha256(registration) if registration else None, code=code_identity(),
                lineage_sha256=sha256(weights/'lineage.json'), lineage=lineage, cells_sha256=digest(planned),
                host=platform.platform(), hardware=platform.machine(), extractor_version=VERSION,
                models={k:dict(v, provider='local-llama.cpp') for k,v in models.items()},
                ready_for_inference=True, blockers=[], max_attempts_per_cell=3, transient_http_statuses=[429,502,503,504],
                context=4096, parallel=1, kv_cache='f16', gpu_layers='all', max_tokens=512, temperature=0, seed=0)
    spec['identity_sha256'] = digest(spec)
    out.mkdir(parents=True, exist_ok=True)
    with (out/'runner.lock').open('a') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        bind(out/'run_spec.json', spec)
        bind(out/'source_snapshot.json',{name:Path(name).read_text() for name in spec['code']})
        bind(out/'planned_cells.json', planned)
        for model, cfg in models.items():
            subset = [c for c in planned if c['model']==model]
            model_out = out/model
            model_out.mkdir(exist_ok=True)
            seen = validate_cache(model_out, subset, spec['identity_sha256'])
            if all(cell_key(c) in seen for c in subset):
                continue
            path = weights/cfg['file']
            if sha256(path) != cfg['sha256']:
                raise ValueError('Served weight hash mismatch')
            with local_server(engine, path, model, out/f'{model}.log', direct_answer) as (call, template):
                bind(out/'template.json', template)
                execute_cells(model_out, spec, subset, call, len(subset) * spec['max_attempts_per_cell'])


if __name__ == '__main__':
    p = argparse.ArgumentParser()
    p.add_argument('weights', type=Path)
    p.add_argument('output', type=Path)
    p.add_argument('split', choices=['development','test','replication'])
    p.add_argument('--decision', type=Path)
    p.add_argument('--direct-answer', action='store_true')
    p.add_argument('--benchmark',type=Path,default=DATA)
    p.add_argument('--registration',type=Path)
    a = p.parse_args()
    run(a.weights,a.output,a.split,a.decision,a.direct_answer,a.benchmark,a.registration)
