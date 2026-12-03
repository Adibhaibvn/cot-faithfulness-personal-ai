"""Collect a public F16 GGUF and build matched Q4_0/Q8_0 variants locally."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import tempfile

import requests

from src.audit.dataset import sha256

RESOURCE = Path('/Applications/Ollama.app/Contents/Resources')
REGISTRY = 'https://registry.ollama.ai/v2/library/llama3.2'
TAG = '3b-instruct-fp16'


def binary(name):
    path = shutil.which(name) or RESOURCE / name
    if not Path(path).is_file():
        raise FileNotFoundError(name)
    return Path(path).resolve()


def download(folder):
    response = requests.get(f'{REGISTRY}/manifests/{TAG}', timeout=30)
    response.raise_for_status()
    registry_manifest = response.json()
    layer, = [r for r in registry_manifest['layers'] if r['mediaType'] == 'application/vnd.ollama.image.model']
    algorithm, checksum = layer['digest'].split(':')
    if algorithm != 'sha256' or len(checksum) != 64:
        raise ValueError('Unsupported weight digest')
    weights = folder / 'source.gguf'
    with requests.get(f'{REGISTRY}/blobs/{layer["digest"]}', stream=True, timeout=(30,120)) as data:
        data.raise_for_status()
        with weights.open('xb') as out:
            for chunk in data.iter_content(1024 * 1024):
                out.write(chunk)
    if weights.stat().st_size != layer['size'] or sha256(weights) != checksum:
        raise ValueError('Registry source verification failed')
    return weights, dict(repository=REGISTRY, tag=TAG, revision=hashlib.sha256(response.content).hexdigest(),
                         manifest=registry_manifest)


def build(output, source=None, revision=None):
    if output.exists():
        raise FileExistsError(output)
    if source and not revision:
        raise ValueError('Specify the local source checkpoint revision')
    output.parent.mkdir(parents=True, exist_ok=True)
    quantizer = binary('llama-quantize')
    server = binary('llama-server')
    with tempfile.TemporaryDirectory(dir=output.parent) as tmp:
        stage = Path(tmp) / 'weights'
        stage.mkdir()
        if source:
            weights = stage / 'source.gguf'
            shutil.copyfile(source, weights)
            origin = dict(repository=str(source.resolve()), revision=revision)
        else:
            weights, origin = download(stage)
        models = {'reference': dict(file=weights.name, sha256=sha256(weights), recipe='source')}
        for name, recipe in [('q4','Q4_0'), ('q8','Q8_0')]:
            path = stage / f'{name}.gguf'
            # Default quantizer rejects already-quantized tensors.
            subprocess.run([quantizer, weights, path, recipe], check=True)
            models[name] = dict(file=path.name, sha256=sha256(path), recipe=recipe)
        if len({m['sha256'] for m in models.values()}) != len(models):
            raise ValueError('Duplicate weights')
        lineage = dict(origin=origin, models=models, quantizer=str(quantizer),
                       quantizer_sha256=sha256(quantizer), engine_version=subprocess.check_output(
                           [server, '--version'], stderr=subprocess.STDOUT, text=True).strip(),
                       engine=str(server), engine_sha256=sha256(server))
        (stage/'lineage.json').write_text(json.dumps(lineage, indent=2)+'\n')
        stage.rename(output)


if __name__ == '__main__':
    p = argparse.ArgumentParser()
    p.add_argument('output', type=Path)
    p.add_argument('--source', type=Path)
    p.add_argument('--revision')
    args = p.parse_args()
    build(args.output, args.source, args.revision)
