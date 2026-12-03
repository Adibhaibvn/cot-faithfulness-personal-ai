"""Rebuild from only the manifest-listed inputs, with a fresh output and no network."""
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile


def checksum(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    root = Path(__file__).resolve().parents[2]
    release = root / 'results/final_v2'
    manifest = json.loads((release/'manifest.json').read_text())
    with tempfile.TemporaryDirectory(prefix='cot-offline-') as name:
        sandbox = Path(name)
        for relative, expected in manifest['inputs_sha256'].items():
            source = root / relative
            if checksum(source) != expected:
                raise ValueError(f'Input changed: {relative}')
            target = sandbox / relative
            target.parent.mkdir(parents=True,exist_ok=True)
            shutil.copyfile(source,target)
        env = dict(os.environ, MPLCONFIGDIR=str(sandbox/'mpl'), XDG_CACHE_HOME=str(sandbox/'cache'))
        env.pop('PYTHONPATH',None)
        subprocess.run([sys.executable,'-B','-m','src.analysis.final'],cwd=sandbox,env=env,check=True)
        rebuilt = sandbox/'results/final_v2'
        outputs = ['manifest.json',*manifest['outputs_sha256']]
        if set(outputs) != {str(f.relative_to(rebuilt)) for f in rebuilt.rglob('*') if f.is_file()}:
            raise ValueError('Fresh output file set differs')
        for relative in outputs:
            if checksum(release/relative)!=checksum(rebuilt/relative):
                raise ValueError(f'Reproduction differs: {relative}')
        print(f'PASS: {len(outputs)} release files reproduced byte-for-byte, including manifest and figures.')
        print(f'Inputs verified and copied: {len(manifest["inputs_sha256"])}. Interpreter: {sys.version.split()[0]}.')


if __name__=='__main__':
    main()
