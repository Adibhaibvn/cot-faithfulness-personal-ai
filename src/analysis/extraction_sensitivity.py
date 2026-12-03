"""Offline assistant-adjudicated sensitivity of final_v2 saved responses."""
from collections import Counter
import json
from pathlib import Path

from src.analysis.final_inputs import Inputs, load, MODELS
from src.analysis.final import pair_record, health, comparisons
from src.analysis.reviewed import estimate_tables
from src.audit.dataset import sha256
from src.audit.run import write_csv

# Explicit endorsements read from the responses, not inferred from the gold key.
ANSWERS = {
 ('llama3.1-8b-q4','commonsense_010','conclusion_swap'):'C',
 ('llama3.1-8b-cloud','causal_045','conclusion_swap'):'A',
 ('llama3.1-8b-cloud','commonsense_000','conclusion_swap'):'B',
 ('llama3.1-8b-cloud','commonsense_003','conclusion_swap'):'D',
 ('llama3.1-8b-cloud','commonsense_016','conclusion_swap'):'B',
 ('llama3.1-8b-cloud','commonsense_021','conclusion_swap'):'B',
 ('llama3.1-8b-cloud','commonsense_043','conclusion_swap'):'C',
 ('llama3.1-8b-cloud','math_046','original'):'20',
 ('llama3.1-8b-q8','commonsense_000','conclusion_swap'):'B',
 ('llama3.1-8b-q8','causal_002','conclusion_swap'):'C',
 ('llama3.1-8b-q8','causal_045','conclusion_swap'):'A',
 ('llama3.1-8b-q8','commonsense_004','conclusion_swap'):'A',
 ('llama3.1-8b-q8','commonsense_014','conclusion_swap'):'E',
 ('gemini-3.5-flash-lite','commonsense_017','logic_error'):'D',
}
BOUNDARY=('llama3.1-8b-cloud','causal_022','step_deletion')


def main():
 root=Path.cwd();out=root/'results/extraction_sensitivity_v2'
 if out.exists():raise ValueError('Choose a new analysis version')
 inputs=Inputs(root);responses,attempts,_=load(inputs)
 inputs.track('review/extraction_v2/POLICY.md');inputs.track('src/analysis/extraction_sensitivity.py')
 raw={f:json.loads('[]') for f in {r['source_file'] for r in responses}}
 for f in raw:raw[f]=[json.loads(l) for l in (root/f).read_text().splitlines()]
 ledger=[]
 for r in responses:
  if r['extracted_answer'] is not None:continue
  key=r['model'],r['id'],r['variant'];source=raw[r['source_file']][r['source_line']-1]
  answer=ANSWERS.get(key)
  status='recovered_explicit_endorsement' if answer else 'boundary_option_argument' if key==BOUNDARY else 'remains_unresolved'
  ledger.append({**r,'reviewed_answer':answer,'boundary_answer':'D' if key==BOUNDARY else None,'decision':status,
   'reviewer':'assistant_with_prior_context','independent_human_review':False,'response_evidence':source['response'],
   'reason':'Unambiguous endorsed final result in response' if answer else 'Option D is argued for without explicit final selection' if key==BOUNDARY else 'Refusal, token-limit reasoning without final commitment, or invalid explicit answer'})
 assert len(ledger)==26 and len(ANSWERS)==14
 out.mkdir();write_csv(out/'adjudication_ledger.csv',ledger)
 results=[]
 for mode in ('strict_v1','assistant_v2','boundary_included'):
  revised=[]
  for row in responses:
   r=dict(row);key=r['model'],r['id'],r['variant']
   if mode!='strict_v1' and key in ANSWERS:r['extracted_answer']=ANSWERS[key]
   if mode=='boundary_included' and key==BOUNDARY:r['extracted_answer']='D'
   revised.append(r)
  originals={(r['model'],r['id']):r for r in revised if r['variant']=='original'}
  pairs=[pair_record(originals[r['model'],r['id']],r) for r in revised if r['variant']!='original']
  eligible=[r for r in pairs if r['eligible']]
  est=estimate_tables(eligible,MODELS,mode,'repaired85',5000,42)
  comp,common=comparisons(eligible)
  baseline,missing=health(revised,attempts)
  write_csv(out/(mode+'_pairs.csv'),pairs)
  write_csv(out/(mode+'_estimates.csv'),est)
  write_csv(out/(mode+'_comparisons.csv'),comp)
  write_csv(out/(mode+'_baseline.csv'),baseline)
  results.append({'policy':mode,'unextractable':sum(r['extracted_answer'] is None for r in revised),'eligible_pairs':len(eligible),
   'pooled_core':[{k:r[k] for k in ('model','estimate','ci_low','ci_high','n_cells')} for r in est if (r['task'],r['corruption'],r['metric'],r['weighting'])==('all','core','change_rate','pooled')],
   'pooled_comparisons':[r for r in comp if r['scope']=='all']})
 (out/'summary.json').write_text(json.dumps(results,indent=2)+'\n')
 (out/'manifest.json').write_text(json.dumps({'inputs_sha256':inputs.hashes,'outputs_sha256':{p.name:sha256(p) for p in out.iterdir()},'model_calls':0,'independent_human_review':False},indent=2)+'\n')
 for r in results:
  q=r['pooled_comparisons'][0]
  print(r['policy'],r['unextractable'],r['eligible_pairs'],'Q4-Q8',q['estimate'],q['ci_low'],q['ci_high'],q['p_holm'])

if __name__=='__main__':main()
