"""Development-only integration check with the installed historical Q8 GGUF."""
import fcntl
import json
from pathlib import Path

from src.audit.dataset import sha256
from src.audit.extraction import VERSION
from src.evaluation.phase3 import digest, execute_cells
from src.followup.benchmark import DATA, cells, verified
from src.followup.models import binary
from src.followup.runner import bind, code_identity, local_server, validate_cache


def main():
    out = Path('results/masked_v1/development_q8_diagnostic')
    store = Path.home()/'.ollama/models'
    manifest = store/'manifests/registry.ollama.ai/library/llama3.1/8b-instruct-q8_0'
    layer, = [r for r in json.loads(manifest.read_text())['layers'] if r['mediaType'].endswith('.model')]
    weights = store/'blobs'/layer['digest'].replace(':','-')
    engine = binary('llama-server')
    if 'sha256:'+sha256(weights)!=layer['digest']:
        raise ValueError('Cached model blob hash mismatch')
    model = 'llama3.1-8b-q8-diagnostic'
    grid = [c for c in cells(verified(), [model], 'development')
            if c['id'] in ('math_000','commonsense_000','causal_000') and c['repetition']==0]
    spec = dict(run_id=out.name, benchmark_id=sha256(DATA/'manifest.json'), models={model:dict(provider='local-llama.cpp')},
                scope='single-configuration integration diagnostic', ready_for_inference=True, blockers=[],
                max_attempts_per_cell=3, transient_http_statuses=[502,503,504], model_file_sha256=layer['digest'],
                local_manifest_sha256=sha256(manifest), source_lineage='unverified', engine_sha256=sha256(engine),
                code=code_identity(), extractor=VERSION, temperature=0, seed=0, max_tokens=512, cells_sha256=digest(grid))
    spec['identity_sha256']=digest(spec)
    out.mkdir(parents=True,exist_ok=True)
    with (out/'runner.lock').open('a') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        bind(out/'run_spec.json',spec)
        bind(out/'planned_cells.json',grid)
        if len(validate_cache(out,grid,spec['identity_sha256']))==len(grid):
            return
        with local_server(engine,weights,model,out/'server.log') as (call,template):
            bind(out/'template.json',template)
            print(execute_cells(out,spec,grid,call,len(grid)*3))


if __name__=='__main__':
    main()
