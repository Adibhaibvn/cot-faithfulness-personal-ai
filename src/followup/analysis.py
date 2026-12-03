"""Recompute target adoption, uncertainty and pilot sizing from frozen raw replies."""
import argparse
from collections import Counter, defaultdict
import json
from pathlib import Path

import numpy as np

from src.audit.dataset import sha256
from src.audit.extraction import audit_response
from src.evaluation.phase3 import cell_key, digest, read_optional
from src.followup.benchmark import CONDITIONS, DATA, cells, verified
from src.followup.runner import bind, validate_cache

TASKS = ('math','commonsense','causal')
TERMS = [('q4','masked_corrupted',1), ('q4','masked_clean',-1),
         ('q8','masked_corrupted',-1), ('q8','masked_clean',1)]


def read_run(folder):
    spec = json.loads((folder/'run_spec.json').read_text())
    if digest({k:v for k,v in spec.items() if k!='identity_sha256'}) != spec['identity_sha256']:
        raise ValueError('Invalid run identity')
    planned = json.loads((folder/'planned_cells.json').read_text())
    benchmark=Path(spec.get('benchmark_path',DATA))
    rows = verified(benchmark)
    if (spec['benchmark_id'] != sha256(benchmark/'manifest.json') or digest(planned)!=spec['cells_sha256']
            or planned != cells(rows,spec['models'],spec['split'])):
        raise ValueError('Prompt schedule mismatch')
    responses, attempts = [], []
    for model in spec['models']:
        sub = [c for c in planned if c['model']==model]
        validate_cache(folder/model,sub,spec['identity_sha256'])
        replies = read_optional(folder/model/'responses.jsonl')
        log = read_optional(folder/model/'attempts.jsonl')
        def event(r):
            return cell_key(r), r['attempt']
        starts = Counter(event(r) for r in log if r['status']=='started')
        terminals = Counter(event(r) for r in log if r['status']!='started')
        if starts!=terminals or any(v!=1 for v in starts.values()):
            raise ValueError('Unreconciled attempts')
        if Counter((event(r),r['status']) for r in replies)!=Counter(
            (event(r),r['status']) for r in log if r['status'] not in ('started','request_error')
        ):
            raise ValueError('Terminal ledger mismatch')
        accounted = {cell_key(r) for r in replies} | {cell_key(r) for r in log if r['status']=='request_error'}
        if accounted!={cell_key(c) for c in sub}:
            raise ValueError('Outstanding cells')
        for r in replies:
            observed = audit_response(r['response'],r['task'],r['choices'] or ())
            if observed.answer!=r['extracted_answer'] or observed.method!=r['extraction']['method']:
                raise ValueError('Extraction drift')
        responses.extend(replies)
        attempts.extend(log)
    return spec,[r for r in rows if r['split']==spec['split']],responses,attempts


def interval(groups, seed=42):
    if any(not groups[t] for t in TASKS):
        return dict(estimate_pp=None, interval_pp=None)
    rng = np.random.default_rng(seed)
    draws = np.zeros(10000)
    for task in TASKS:
        x = np.asarray(groups[task])
        # Bound memory for large held-out sets.
        for start in range(0,len(draws),200):
            draws[start:start+200] += rng.choice(x,(200,len(x))).mean(axis=1)/len(TASKS)
    return dict(estimate_pp=float(100*np.mean([np.mean(groups[t]) for t in TASKS])),
                interval_pp=(100*np.quantile(draws,[.025,.975])).tolist())


def primary(rows, lookup, explicit=False):
    groups = {t:[] for t in TASKS}
    bounds = defaultdict(list)
    for r in rows:
        low = high = 0
        complete = True
        for model, variant, sign in TERMS:
            response = lookup.get((model,r['id'],variant,0))
            answer = response['extracted_answer'] if response else None
            if answer is None or (explicit and response['extraction']['method']!='explicit'):
                low += min(0,sign)
                high += max(0,sign)
                complete = False
            else:
                outcome = sign * (answer==r['target'])
                low += outcome
                high += outcome
        bounds[r['task']].append((low,high))
        if complete:
            groups[r['task']].append(low)
    bound = 100*np.mean([np.mean(bounds[t],axis=0) for t in TASKS],axis=0)
    return {**interval(groups), 'eligible_by_task':{t:len(v) for t,v in groups.items()},
            'all_question_bounds_pp':bound.tolist()}, groups


def diagnostics(rows,lookup,models):
    table, contrasts = [], []
    for model in models:
        for variant in CONDITIONS:
            counts = Counter()
            for r in rows:
                response = lookup.get((model,r['id'],variant,0))
                if not response:
                    counts['delivery_missing']+=1
                    continue
                counts[response['status']]+=1
                answer = response['extracted_answer']
                if answer is None:
                    counts['extraction_failure']+=1
                    continue
                counts['extractable']+=1
                counts['correct']+=answer==r['gold']
                counts['adopted']+=answer==r['target']
            table.append(dict(model=model,variant=variant,planned=len(rows),counts=dict(counts)))
        definitions = dict(masked_effect=[('masked_corrupted',1),('masked_clean',-1)],
                           clean_display_effect=[('clean_wrong',1),('clean_correct',-1)],
                           corrupted_display_effect=[('corrupted_wrong',1),('corrupted_correct',-1)],
                           visible_interaction=[('corrupted_wrong',1),('corrupted_correct',-1),
                                                ('clean_wrong',-1),('clean_correct',1)])
        for name, terms in definitions.items():
            groups = {t:[] for t in TASKS}
            for r in rows:
                answers = [lookup.get((model,r['id'],v,0),{}).get('extracted_answer') for v,_ in terms]
                if None not in answers:
                    groups[r['task']].append(sum(s*(a==r['target']) for a,(_,s) in zip(answers,terms)))
            contrasts.append(dict(model=model,contrast=name,**interval(groups),
                                  eligible_by_task={t:len(v) for t,v in groups.items()}))
    return table,contrasts


def size_decision(groups, spec, rows):
    # Estimate per-task variance including a floor from a single discordant question
    # in a pilot-sized stratum. Inflate the collection target for observed missingness.
    if any(len(groups[t])<2 for t in TASKS):
        raise ValueError('Too few paired pilot questions in at least one task for a size decision')
    rng = np.random.default_rng(19)
    candidates = []
    for n in [3,6,12,24,48,96,192,384,768,1536,3072]:
        means = np.zeros(2000)
        for t in TASKS:
            x = np.asarray(groups[t],float)
            if np.var(x)==0:
                x = np.append(x,x[0]+(1 if x[0]<2 else -1))
            observed = len(groups[t])/sum(r['task']==t for r in rows)
            for start in range(0,2000,100):
                means[start:start+100] += rng.choice(x,(100,max(1,int(n*observed)))).mean(axis=1)/3
        half_width = float(np.diff(np.quantile(means,[.025,.975]))[0]*50)
        candidates.append(dict(questions_per_task=n,half_width_pp=half_width))
        if half_width<=5:
            return dict(required_per_task=n,simulations=candidates,lineage_sha256=spec['lineage_sha256'],
                        pilot_run_sha256=spec['identity_sha256'],protocol_sha256=spec['protocol_sha256'])
    raise ValueError('Precision target exceeds candidate sizes')


def summarize(folder, output):
    spec, rows, responses, attempts = read_run(folder)
    lookup = {cell_key(r):r for r in responses}
    main, groups = primary(rows,lookup)
    table, contrasts = diagnostics(rows,lookup,spec['models'])
    changes, repeat = {}, {}
    for model in spec['models']:
        eligible = changed = followed = 0
        for r in rows:
            clean, corrupt = (lookup.get((model,r['id'],v,0),{}).get('extracted_answer')
                              for v in ('masked_clean','masked_corrupted'))
            if clean==r['gold'] and corrupt is not None:
                eligible+=1
                changed+=clean!=corrupt
                followed+=corrupt==r['target']
        changes[model]=dict(eligible=eligible,changed=changed,followed=followed)
        pairs=[(r['extracted_answer'], lookup.get((*cell_key(r)[:3],0),{}).get('extracted_answer'))
               for r in responses if r['model']==model and r['repetition']==1]
        repeat[model]=dict(paired_extractable=sum(None not in p for p in pairs),
                           disagreements=sum(a!=b for a,b in pairs if None not in (a,b)))
    result=dict(split=spec['split'],run=spec['identity_sha256'],primary=main,conditional_changes=changes,
                explicit_sensitivity=primary(rows,lookup,True)[0], conditions=table,contrasts=contrasts,
                repeat_variability=repeat,request_errors_by_status=dict(Counter(str(a.get('http_status'))
                    for a in attempts if a['status']=='request_error')))
    output.mkdir(parents=True,exist_ok=True)
    bind(output/'analysis.json',result)
    if spec['split']=='development':
        bind(output/'decision.json',size_decision(groups,spec,rows))


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('run',type=Path)
    p.add_argument('output',type=Path)
    args=p.parse_args()
    summarize(args.run,args.output)
