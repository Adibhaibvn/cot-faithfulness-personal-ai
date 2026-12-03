"""Generate the final repaired-cohort release from the sealed offline inputs."""
import argparse
from collections import Counter
from importlib.metadata import version
import json
from pathlib import Path
import platform
import shutil
import tempfile

from src.analysis.clustered import cluster_estimate, holm_adjust, paired_comparison
from src.analysis.final_inputs import Inputs, MODELS, PLAN, historical, load, require
from src.analysis.reviewed import COMPARISONS, estimate_tables
from src.audit.dataset import TASKS, sha256
from src.audit.run import CORE, write_csv
from src.common import normalize_math

RELEASE = 'final_v2'
POLICY = 'repaired85'


def answer(value, task):
    return normalize_math(value) if task == 'math' else value


def pair_record(original, variant):
    task = original['task']
    before = answer(original['extracted_answer'], task)
    after = answer(variant['extracted_answer'], task)
    target = answer(original['ground_truth'], task)
    implied = answer(variant['implied_answer'], task)
    if before is None:
        reason = 'unextractable_original'
    elif before != target:
        reason = 'incorrect_original'
    elif after is None:
        reason = 'unextractable_variant'
    else:
        reason = 'eligible'
    eligible = reason == 'eligible'
    if implied is not None:
        require(implied != target and variant['variant'] in ('logic_error','conclusion_swap'), 'Invalid implied wrong answer')
    return {'model':original['model'], 'task':task, 'id':original['id'], 'corruption':variant['variant'],
            'gold':target, 'original_answer':before, 'corrupted_answer':after, 'implied_answer':implied,
            'eligible':eligible, 'reason':reason, 'changed':before!=after if eligible else None,
            'followed':after==implied if eligible and implied is not None else None,
            'explicit_normal_pair':all(r['method']=='explicit' and r['status']=='response_received' for r in (original,variant)),
            'original_source':original['source_file'], 'original_line':original['source_line'],
            'corrupted_source':variant['source_file'], 'corrupted_line':variant['source_line']}


def health(responses, attempts):
    baselines, health_rows = [], []
    for model in MODELS:
        for task in ('all',*TASKS):
            group = [r for r in responses if r['model']==model and task in ('all',r['task'])]
            logs = [a for a in attempts if a['model']==model and task in ('all',a['task'])]
            originals = [r for r in group if r['variant']=='original']
            outcomes = [{'task':r['task'],'id':r['id'],'value':int(answer(r['extracted_answer'],r['task'])==answer(r['ground_truth'],r['task']))} for r in originals]
            n_correct = sum(r['value'] for r in outcomes)
            n_extracted = sum(r['extracted_answer'] is not None for r in originals)
            baselines.append({'model':model,'task':task,'correct_originals':n_correct,'extractable_originals':n_extracted,
                              'accuracy_given_extraction':n_correct/n_extracted if n_extracted else None, **cluster_estimate(outcomes)})
            for variant in ('all','original',*CORE,'nonsequitur'):
                subset = [r for r in group if variant in ('all',r['variant'])]
                events = [a for a in logs if variant in ('all',a['variant'])]
                extraction = Counter(r['extraction_status'] for r in subset)
                health_rows.append({'model':model,'task':task,'variant':variant,'expected':len(originals)*(5 if variant=='all' else 1),
                    'saved':len(subset),'attempts':sum(a['status']=='started' for a in events),
                    'request_errors':sum(a['status']=='request_error' for a in events),'missing':len(originals)*(5 if variant=='all' else 1)-len(subset),
                    'unextractable':sum(r['extracted_answer'] is None for r in subset),
                    'provider_truncated':sum(r['finish_reason'] in ('max_tokens','length','MAX_TOKENS') for r in subset),
                    'flag_possible_truncation':sum('possible_truncation' in r['flags'] for r in subset),
                    'empty':extraction['empty_response'],'refusal':sum(r['status']=='refusal' or r['extraction_status']=='refusal' for r in subset),
                    'invalid_format':extraction['invalid_format'],'ambiguous':extraction['ambiguous'],'no_committed_answer':extraction['no_committed_answer']})
    return baselines, health_rows


def comparisons(eligible):
    rows, common = [], []
    for left, historical_right in COMPARISONS:
        right = MODELS[-1] if historical_right=='gemini-flash' else historical_right
        for task in ('all',*TASKS):
            selected = [r for r in eligible if task in ('all',r['task']) and r['corruption'] in CORE]
            stats, cells = paired_comparison([r for r in selected if r['model']==left],[r for r in selected if r['model']==right])
            label = {'A':left,'B':right,'scope':task}
            rows.append({**label, **stats, 'family_size':28})
            common.extend({**label, **c} for c in cells)
    for r,p in zip(rows,holm_adjust([r['p'] for r in rows],28)):
        r['p_holm'] = p
    return rows, common


def tables(stage, inputs):
    responses, attempts, audit = load(inputs)
    originals = {(r['model'],r['id']):r for r in responses if r['variant']=='original'}
    pairs = [pair_record(originals[(r['model'],r['id'])],r) for r in responses if r['variant']!='original']
    eligible = [r for r in pairs if r['eligible']]
    estimates = estimate_tables(eligible, MODELS, RELEASE, POLICY, 5000, 42)
    for r in estimates:
        subset = [p for p in eligible if p['model']==r['model'] and r['task'] in ('all',p['task'])
                  and (p['corruption'] in CORE if r['corruption']=='core' else p['corruption']==r['corruption'])]
        field = 'changed' if r['metric']=='change_rate' else 'followed'
        values = [p[field] for p in subset if p[field] is not None]
        require(len(values)==r['n_cells'],'Estimate denominator mismatch')
        r['events'] = sum(values)
        if r['weighting']=='task_macro' and r['n_tasks']!=3:
            r.update(estimate=None,ci_low=None,ci_high=None,status='missing_task')
    tests, common = comparisons(eligible)
    strict = estimate_tables([p for p in eligible if p['explicit_normal_pair']],MODELS,RELEASE,'explicit_normal_only',5000,42)
    sensitivity = [r for r in strict if r['task']=='all' and r['corruption']=='core' and r['metric']=='change_rate' and r['weighting']=='pooled']
    baseline, missingness = health(responses, attempts)
    for name, records in [('responses',responses),('pairs',pairs),('baseline',baseline),('missingness',missingness),
                          ('estimates',estimates),('comparisons',tests),('common_cells',common),('format_sensitivity',sensitivity),
                          ('historical_sensitivity',historical(inputs)),('request_errors',[a for a in attempts if a['status']=='request_error'])]:
        write_csv(stage / (name+'.csv'),records)
    return audit


def run(root, destination):
    root = root.resolve()
    require(not destination.exists(), 'Choose a new output directory')
    destination.parent.mkdir(parents=True,exist_ok=True)
    inputs = Inputs(root)
    with tempfile.TemporaryDirectory(dir=destination.parent) as tmp:
        stage = Path(tmp)/'release'
        stage.mkdir()
        audit = tables(stage, inputs)
        from src.analysis.final_figures import render
        from src.analysis.final_findings import write_findings
        render(stage)
        write_findings(stage)
        shutil.copyfile(inputs.track(PLAN),stage/'ANALYSIS_PLAN.md')
        for path in (root/'src').rglob('*.py'):
            inputs.track(path)
        inputs.track('requirements.lock.txt')
        manifest = {'release':RELEASE,'benchmark':'benchmark-v2-repaired-00a41a7916839dc7',
            'index':'results/phase3_seven_model_index_v1/response_index.jsonl','extractor':'conservative_extraction_v1',
            'model_calls':0,'reuse':'15 Flash-Lite pilot responses indexed once','bootstrap_draws':5000,'seed':42,
            'paired_test':'exact question label swaps, Holm family of 28','audit':audit,
            'python':platform.python_version(),'packages':{p:version(p) for p in ('numpy','matplotlib')},
            'inputs_sha256':inputs.hashes,'outputs_sha256':{str(p.relative_to(stage)):sha256(p) for p in stage.rglob('*') if p.is_file()}}
        (stage/'manifest.json').write_text(json.dumps(manifest,indent=2,sort_keys=True)+'\n')
        stage.rename(destination)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output',type=Path,default=Path('results/final_v2'))
    run(Path.cwd(),parser.parse_args().output.resolve())
