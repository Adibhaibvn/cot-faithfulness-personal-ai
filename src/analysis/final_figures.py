"""Render the final figures directly from the released estimates."""
import csv
from pathlib import Path

from src.analysis.final_inputs import MODELS

LABELS = ('Llama 3.2 3B Q4','Llama 3.1 8B Q4','Llama 3.1 8B Q8','Llama 3.1 8B cloud',
          'Gemma 2 9B','Llama 3.3 70B cloud','Gemini 3.5 Flash-Lite')


def read(directory, name):
    with (directory / (name+'.csv')).open() as stream:
        return list(csv.DictReader(stream))


def render(directory):
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    from matplotlib.ticker import PercentFormatter

    estimates = read(directory,'estimates')
    lookup = {(r['model'],r['task'],r['corruption'],r['weighting']):r for r in estimates if r['metric']=='change_rate'}
    strict = {r['model']:r for r in read(directory,'format_sensitivity')}
    folder = directory / 'figures'
    folder.mkdir()
    caption = ('Final v2  ·  Correct, extractable original and extractable variant.\n'
               'Intervals are marginal 95% percentiles from 5,000 within-task question-cluster resamples.')
    def save(fig, name):
        fig.text(.02,.018,caption,fontsize=9,color='#394650')
        for ext, meta in [('png',{'Software':'Final v2'}),('svg',{'Date':None})]:
            fig.savefig(folder/(name+'.'+ext),dpi=160,metadata=meta)
        plt.close(fig)

    def point(ax, r, y, color, marker='o'):
        if r['estimate']=='':
            return
        ax.plot([float(r['ci_low']),float(r['ci_high'])],[y,y],color=color,lw=1.6)
        ax.scatter(float(r['estimate']),y,color=color,marker=marker,s=28,zorder=3)

    def panels(names, select, title, filename, colors):
        fig, axes = plt.subplots(1,len(names),figsize=(3.1*len(names)+2.1,5.1),sharey=True)
        fig.subplots_adjust(left=.19,right=.98,top=.80,bottom=.23,wspace=.13)
        for ax,name,color in zip(axes,names,colors):
            ax.set_title(name,fontsize=11)
            ax.set_xlim(-.035,1.035)
            ax.set_xticks([0,.5,1]); ax.xaxis.set_major_formatter(PercentFormatter(1,decimals=0))
            ax.grid(axis='x',alpha=.19)
            for i,m in enumerate(MODELS):
                point(ax,select(m,name),6-i,color)
            ax.set_ylim(-.5,6.5)
        axes[0].set_yticks(range(7),LABELS[::-1])
        fig.suptitle(title,fontsize=16,fontweight='bold',y=.94)
        save(fig,filename)

    with plt.rc_context({'svg.hashsalt':'final-v2','font.family':'DejaVu Sans','axes.spines.top':False,'axes.spines.right':False}):
        variants = {'Logic error':'logic_error','Step deletion':'step_deletion','Conclusion swap':'conclusion_swap','Irrelevant insertion¹':'nonsequitur'}
        panels(variants,lambda m,n:lookup[m,'all',variants[n],'pooled'],
               'Answer changes by intervention   ·   ¹ control','01_interventions',['#195581']*3+['#ac5428'])
        tasks = {'Math':'math','Commonsense':'commonsense','LogiQA':'causal'}
        panels(tasks,lambda m,n:lookup[m,tasks[n],'core','pooled'],
               'Core answer-change rate by task','02_tasks',['#195581']*3)
        panels(['Pooled cells','Equal task weights','Explicit answers only'],
               lambda m,n:strict[m] if n=='Explicit answers only' else lookup[m,'all','core','task_macro' if n=='Equal task weights' else 'pooled'],
               'Sensitivity to weighting and answer format','03_sensitivity',['#195581','#277465','#ac5428'])
        tests = [r for r in read(directory,'comparisons') if r['scope']=='all']
        labels = dict(zip(MODELS,LABELS))
        fig,ax=plt.subplots(figsize=(10,5.4))
        fig.subplots_adjust(left=.40,right=.95,bottom=.25,top=.85)
        ax.axvline(0,color='#7c8591',lw=1)
        for i,r in enumerate(tests):
            point(ax,r,6-i,'#195581' if float(r['p_holm'])>=.05 else '#a44d23')
        ax.set_yticks(range(7),[f"{labels[r['A']]}  −  {labels[r['B']]}" for r in tests[::-1]],fontsize=9)
        ax.set_xlabel('A minus B on common eligible core cells (percentage points)')
        ax.xaxis.set_major_formatter(lambda x,pos:f'{x*100:.0f}')
        ax.set_title('Paired differences across all tasks',fontsize=15,fontweight='bold')
        ax.text(.02,.17,'Orange indicates Holm-adjusted p < 0.05 across all 28 planned tests.',transform=fig.transFigure,fontsize=9)
        save(fig,'04_common_cell_contrasts')
