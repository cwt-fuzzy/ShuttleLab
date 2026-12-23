"""Publication-style verification figure from actual API test and actual live trace."""
from pathlib import Path
import json
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.colors import ListedColormap
from matplotlib.ticker import MaxNLocator
ROOT=Path(__file__).resolve().parent/'results_v2_integrated'
v=json.loads((ROOT/'validation.json').read_text());trace=json.loads((ROOT/'example_deployed_trace.json').read_text())
games=v['games'];events=[s for r in trace['rallies'] for s in r['strokes']]
d=next(s for s in events if 'decision' in s);proof=d['decision_evidence']
plt.rcParams.update({'font.family':'DejaVu Sans','font.size':10,'axes.spines.top':False,'axes.spines.right':False,'axes.labelcolor':'#263b49','xtick.color':'#3c5361','ytick.color':'#3c5361','axes.titleweight':'bold','axes.titlesize':12})
fig,ax=plt.subplots(2,2,figsize=(13.5,9),layout='constrained')
fig.suptitle('ShuttleLab V2 · Laboratory-to-live decision verification',fontsize=19,weight='bold',color='#203745')
a,b,c,f=ax.flat
keys=['p1','p2','rallies','strokes','lengths','searches','rollouts','decisions']
names=[g['opponent']+' / '+('AI' if g['policy']=='Adaptive' else 'Attack') for g in games]
mat=np.array([[g['parity'][k] for k in keys] for g in games],int)
a.imshow(mat,vmin=0,vmax=1,aspect='auto',cmap=ListedColormap(['#df8665','#228f81']))
a.set_xticks(np.arange(8),['P1 pts','P2 pts','Rallies','Strokes','Lengths','Searches','MC draws','Decisions'],rotation=33,ha='right')
a.set_yticks(np.arange(6),names);a.set_xticks(np.arange(-.5,8,1),minor=True);a.set_yticks(np.arange(-.5,6,1),minor=True);a.grid(which='minor',color='white',lw=2);a.tick_params(which='minor',bottom=False,left=False)
for i in range(6):
    for j in range(8):a.text(j,i,'OK' if mat[i,j] else 'FAIL',ha='center',va='center',color='white',fontsize=9,weight='bold')
a.set_title('A   Exact replay: 6 games × 8 checks',loc='left')
rank=proof['candidates'];y=np.arange(len(rank))
# Selected minus each candidate, intervals preserve correlation via shared action values.
gaps=np.array([r['gap']*100 for r in rank]);bounds=np.array([r['gap_interval'] for r in rank])*100
b.axvline(0,color='#8b9aa3',ls='--',lw=1)
for i,(r,g) in enumerate(zip(rank,gaps)):
    col='#168e7e' if r['strategy']==d['decision']['selected_strategy'] else '#5388a5'
    b.errorbar(g,i,xerr=[[max(0,g-bounds[i,0])],[max(0,bounds[i,1]-g)]],fmt='o',color=col,capsize=3,markersize=6)
b.set_yticks(y,[r['strategy'] for r in rank]);b.invert_yaxis();b.set_xlabel('Selected − candidate value (pp)\nApprox. MC intervals · 512 draws per post-state');b.grid(axis='x',alpha=.25)
b.set_title('B   First live search · shared-draw uncertainty',loc='left')

pts=np.array([[0,0]]+[r['score_after'] for r in trace['rallies']])
c.step(np.arange(len(pts)),pts[:,0],where='post',color='#218d92',lw=2.3,label='P1 adaptive')
c.step(np.arange(len(pts)),pts[:,1],where='post',color='#dc9c46',lw=2.3,label='P2 balanced')
c.set_xlabel('Completed rally');c.set_ylabel('Score');c.set_title('C   Replayed score path · seed 2027',loc='left');c.legend(loc='upper left',frameon=False);c.grid(alpha=.25);c.yaxis.set_major_locator(MaxNLocator(integer=True))
c.text(len(pts)-1,pts[-1,0]+.7,str(pts[-1,0]),ha='right',color='#218d92',weight='bold')
c.text(len(pts)-1,pts[-1,1]+.7,str(pts[-1,1]),ha='right',color='#bd7c28',weight='bold')
for yes,label,color in [(False,'No MC search','#7d9aaa'),(True,'Live MC search','#1d9584')]:
    arr=[(i+1,e['telemetry']['compute_ms']) for i,e in enumerate(events) if ('decision' in e)==yes]
    f.scatter(*np.array(arr).T,s=13,c=color,alpha=.7,label=label,edgecolors='none')
f.set_yscale('log');f.set_ylabel('Backend computation (ms, log)');f.set_xlabel('Committed stroke');f.grid(alpha=.23,which='both');f.set_title('D   Stroke-level backend compute time',loc='left');f.legend(loc='upper right',frameon=False)
fig.savefig(ROOT/'integration_validation.png',dpi=200,facecolor='white')
