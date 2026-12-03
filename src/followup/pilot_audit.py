"""Verify the saved development pilot, matched weights and size decision offline."""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path

from src.audit.dataset import sha256
from src.followup.analysis import primary, read_run, size_decision
from src.evaluation.phase3 import cell_key, digest
from src.followup.gguf import identifiers


def verify_pilot(folder, decision, weights):
    spec, rows, replies, attempts = read_run(folder)
    if spec['split'] != 'development' or not spec['direct_answer']:
        raise ValueError('Expected the amended direct-answer development pilot')
    snapshot = json.loads((folder/'source_snapshot.json').read_text())
    if {p:hashlib.sha256(source.encode()).hexdigest() for p,source in snapshot.items()} != spec['code']:
        raise ValueError('Pilot source snapshot does not match the saved code hashes')
    lineage = weights/'lineage.json'
    if sha256(lineage) != spec['lineage_sha256'] or json.loads(lineage.read_text()) != spec['lineage']:
        raise ValueError('Weight lineage changed since the pilot')
    models = spec['lineage']['models']
    if set(models) != {'q4','q8','reference'}:
        raise ValueError('Expected three matched weight formats')
    base, = [layer for layer in spec['lineage']['origin']['manifest']['layers']
             if layer['mediaType'].endswith('.model')]
    if base['digest'] != 'sha256:'+models['reference']['sha256']:
        raise ValueError('Reference weights differ from the pinned source layer')
    expected_formats = {'reference':1, 'q4':2, 'q8':7}
    tokenizers = {}
    for name, entry in models.items():
        path = weights/entry['file']
        if sha256(path) != entry['sha256']:
            raise ValueError(f'Pilot weight digest mismatch for {name}')
        header = identifiers(path)
        if header.pop('general.file_type') != expected_formats[name] or not header:
            raise ValueError(f'Unexpected GGUF format or tokenizer metadata for {name}')
        tokenizers[name] = digest(header)
    if len(set(tokenizers.values())) != 1:
        raise ValueError('Pilot tokenizers differ across model variants')
    engine = Path(spec['lineage']['engine'])
    if sha256(engine) != spec['lineage']['engine_sha256']:
        raise ValueError('Pilot runtime digest mismatch')
    if sha256(Path(spec['lineage']['quantizer'])) != spec['lineage']['quantizer_sha256']:
        raise ValueError('Pilot quantizer digest mismatch')
    for lib, checksum in spec.get('runtime_libraries', {}).items():
        if sha256(engine.parent/lib) != checksum:
            raise ValueError(f'Pilot runtime library digest mismatch for {lib}')
    for response in replies:
        meta = response['metadata']
        recorded_raw = response['raw_response']
        if (meta['returned_model_id'] != response['model'] or recorded_raw['model'] != response['model']
            or meta['usage']['completion_tokens'] > spec['max_tokens']):
            raise ValueError('Model identity or completion budget mismatch')
    lookup = {cell_key(r):r for r in replies}
    _, groups = primary(rows,lookup)
    reproduced = size_decision(groups,spec,rows)
    if reproduced != json.loads(decision.read_text()):
        raise ValueError('Sample-size decision does not match the pilot')
    return dict(status='verified', run_identity=spec['identity_sha256'],
                raw_responses=len(replies),
                attempts=dict(Counter(r['status'] for r in attempts)),
                unique_questions=len(rows), responses_by_model=dict(Counter(r['model'] for r in replies)),
                missing_extractions=sum(r['extracted_answer'] is None for r in replies),
                max_completion_tokens=max(r['metadata']['usage']['completion_tokens'] for r in replies),
                template_digest=json.loads((folder/'template.json').read_text()),
                gguf_file_types=expected_formats, tokenizer_digests=tokenizers,
                models=models, decision_sha256=sha256(decision),
                required_per_task=reproduced['required_per_task'])


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    for name in ('folder','decision','weights'):
        parser.add_argument(name,type=Path)
    args = parser.parse_args()
    print(json.dumps(verify_pilot(args.folder,args.decision,args.weights),indent=2))
