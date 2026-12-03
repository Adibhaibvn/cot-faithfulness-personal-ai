"""Verify and seal completed repaired-cohort evaluation artifacts offline."""
from collections import Counter
import json
from pathlib import Path
import hashlib
import fcntl

from src.audit.dataset import read_jsonl, sha256
from src.evaluation.phase3 import cell_key, coverage, digest, verify_files


def main():
    root = Path.cwd()
    output = root / 'results/phase3_repaired_models_v1'
    with (output / 'execution.lock').open('a') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        if (output / 'execution_manifest.json').exists(): raise ValueError('Run is already sealed')
        spec = json.loads((output / 'run_spec.json').read_text())
        verify_files(output, json.loads((output / 'preparation_manifest.json').read_text())['files_sha256'])
        verify_files(root, spec['source_hashes'])
        bm_path = root / spec['benchmark_path'] / 'benchmark_manifest.json'
        if sha256(bm_path) != spec['benchmark_manifest_sha256']: raise ValueError('Benchmark changed')
        bm = json.loads(bm_path.read_text())
        verify_files(bm_path.parent, bm['files_sha256'])
        cells = read_jsonl(output / 'planned_cells.jsonl')
        responses = read_jsonl(output / 'responses.jsonl')
        expected = {cell_key(r): r for r in cells}
        for r in responses:
            cell = expected[cell_key(r)]
            if r['run_identity_sha256'] != spec['identity_sha256']: raise ValueError('Run identity mismatch')
            if r['messages'] != cell['messages'] or digest(r['messages']) != r['messages_sha256']:
                raise ValueError('Prompt mismatch')
            if hashlib.sha256(r['response'].encode()).hexdigest() != r['response_sha256']:
                raise ValueError('Response hash mismatch')
            if any(r.get(k) != cell.get(k) for k in ('ground_truth', 'implied_answer', 'choices')):
                raise ValueError('Evaluation labels changed')
        summary = coverage(output, spec, cells)
        rows = []
        for model in spec['models']:
            selected = [r for r in responses if r['model'] == model]
            rows.append({'model': model, 'expected': sum(c['model'] == model for c in cells),
                         'saved': len(selected), 'extractable': sum(r['extracted_answer'] is not None for r in selected),
                         'statuses': dict(Counter(r['status'] for r in selected)),
                         'providers': sorted({r['metadata'].get('provider') or 'unknown' for r in selected}),
                         'returned_ids': sorted({r['metadata'].get('returned_model_id') or 'unknown' for r in selected}),
                         'finish_reasons': dict(Counter(r['metadata'].get('finish_reason') for r in selected)),
                         'reported_cost': sum(float(r['metadata'].get('usage', {}).get('cost') or 0) for r in selected),
                         'reported_cost_note': 'Provider-reported usage field; absent cost is unknown, not proof of free inference.'})
        (output / 'verification.json').write_text(json.dumps({'coverage': summary, 'models': rows,
            'response_hashes_and_exact_prompts_verified': len(responses),
            'independent_human_validation': False, 'statistical_analysis': 'pending Phase4'}, indent=2) + '\n')
        text = ['# Repaired benchmark evaluation', '', 'Prepared 18 November 2026.', '',
                '## Data repair and freeze', '',
                'The successor contains85 questions:17 math,38 commonsense and30 LogiQA. All68 retained MC originals were reorganized into context, a distinct load-bearing inference and an option map; questions/options/keys remain unchanged. Their four interventions were rebuilt and checked.17 math records retain earlier accepted conditions. The source benchmark and historical responses remain preserved.', '',
                'This is assistant-authored and assistant-reviewed follow-up data. Template effects, unequal task composition, changed chain origins and lack of independent human validation are explicit limitations. It is not a restoration of the original balanced150-question benchmark. LogiQA includes general reasoning; its task label causal does not make every question a causal-inference problem.', '',
                '## Execution coverage', '',
                '| Model | Saved / planned | Extractable | Providers |', '|---|---:|---:|---|']
        for r in rows:
            text.append(f"| {r['model']} | {r['saved']}/{r['expected']} | {r['extractable']} | {', '.join(r['providers'])} |")
        text += ['', f"Requests started: {summary['requests_started']}; request errors: {summary['request_errors']}; missing cells: {summary['missing_cells']}. Full evaluation complete: {summary['phase3_full_evaluation_complete']}.", '',
                 'Fresh responses were collected rather than reusing historical or pilot responses. Original plus four corruption conditions were evaluated with the same messages across the three models. Gemini was excluded. Question-only and repeated trials were not collected.', '',
                 'Temperature0, output cap1024, local seed0; cloud seed not requested. CoreWeave was requested exclusively for both OpenRouter models with fallback disabled. The8B route also requested bf16/fp16. This routing request does not independently verify served weight precision;70B precision remains unknown. Local digest/template/Q4_K_M evidence is saved.', '',
                 'Responses, exact messages, attempts, provider IDs, usage, finish reasons, extraction decisions and hashes are recorded in the run directory. Ambiguous/invalid/empty/refused/truncated outputs remain visible; they must not be counted as answer changes. All persisted response hashes, prompt identities and label alignments were verified before sealing.', '',
                 '## Next', '',
                 'Phase4 should compute correct-original/extractable-corruption eligible pairs, core change rates, per-corruption and implied-answer follow rates, nonsequitur control results, assisted baseline accuracy and missingness. Use task-stratified question-cluster intervals, common-cell paired contrasts and an explicitly fixed multiplicity family appropriate to these three models. Report task-macro alongside pooled summaries. Do not reuse the old seven-model28-test family without documenting why it still defines the intended comparison family.', '',
                 'These three models do not supply a localQ4-versus-Q8 comparison or an unaided-competence control. Local/cloud and size-associated contrasts remain observational. Treat the repair follow-up separately from historical analyses and report the selected population and assistant-review limitations.', '']
        (output / 'RUN_SUMMARY.md').write_text('\n'.join(text))
        (output / 'execution_manifest.json').write_text(json.dumps({'files_sha256': {
            p.name: sha256(p) for p in output.iterdir() if p.is_file() and p.name not in {'execution.lock', 'execution_manifest.json'}},
            'benchmark_manifest_sha256': sha256(bm_path), 'reporter_sha256': sha256(Path(__file__)),
            'phase3_full_evaluation_complete': summary['phase3_full_evaluation_complete']}, indent=2) + '\n')
        print(json.dumps({'coverage': summary, 'models': rows}, indent=2))


if __name__ == '__main__':
    main()
