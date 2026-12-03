"""Render paper tables and figures from held-out analysis outputs."""
import argparse
import csv
import json
from pathlib import Path

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt


def render(test, replication, output):
    studies = [json.loads((p/'analysis.json').read_text()) for p in (test,replication)]
    if [s['split'] for s in studies]!=['test','replication'] or studies[0]['run']==studies[1]['run']:
        raise ValueError('Separate test and replication results required')
    output.mkdir(parents=True,exist_ok=False)
    with (output/'condition_counts.csv').open('w') as stream:
        fields = ('split','model','variant','planned','extractable','correct','adopted','delivery_missing','extraction_failure','refusal','truncated')
        writer=csv.DictWriter(stream,fieldnames=fields)
        writer.writeheader()
        for s in studies:
            for row in s['conditions']:
                writer.writerow({**{k:row[k] for k in ('model','variant','planned')},'split':s['split'],
                                 **{k:row['counts'].get(k,0) for k in fields[4:]}})
    for contrasts,filename in [(['masked_effect'],'masked_effects'),(['clean_display_effect','corrupted_display_effect'],'display_effects')]:
        fig, axes = plt.subplots(len(contrasts),2,figsize=(9,3.1*len(contrasts)),squeeze=False,layout='constrained')
        for col,s in enumerate(studies):
            for ax,name in zip(axes[:,col],contrasts):
                for i,m in enumerate(['q4','q8','reference']):
                    row=next(r for r in s['contrasts'] if r['contrast']==name and r['model']==m)
                    if row['estimate_pp'] is not None:
                        low,high=row['interval_pp']
                        ax.plot([low,high],[i,i],color='#22547a')
                        ax.plot(row['estimate_pp'],i,'o',color='#22547a')
                ax.axvline(0,color='gray',ls=':',lw=1)
                ax.set_yticks([0,1,2],['Q4','Q8','F16'])
                ax.set_title(f"{s['split'].title()} · {name.replace('_',' ')}")
                ax.set_xlabel('Change in target adoption (percentage points)')
        fig.savefig(output/f'{filename}.png',dpi=200)
        plt.close(fig)
    with (output/'primary.csv').open('w') as stream:
        writer=csv.writer(stream)
        writer.writerow(['split','estimate_pp','lower_95','upper_95','math_n','commonsense_n','logic_n'])
        for s in studies:
            p=s['primary']
            writer.writerow([s['split'],p['estimate_pp'],*(p['interval_pp'] or (None,None)),
                             *(p['eligible_by_task'][t] for t in ('math','commonsense','causal'))])


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    for name in ('test','replication','output'):
        parser.add_argument(name,type=Path)
    args=parser.parse_args()
    render(args.test,args.replication,args.output)
