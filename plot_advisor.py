"""Create research figures from saved real sensitivity results and an actual reproducible local search."""
import json
from pathlib import Path
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from advisor_engine import Engine,explain,OUT,LABELS
ROOT=Path(__file__).resolve().parent
c1='#267F9F';c2='#DFA14B';c3='#129B88';c4='#7899AB';ink='#203746'
plt.rcParams.update({'font.family':'DejaVu Sans','font.size':10,'axes.spines.top':False,'axes.spines.right':False,
 'axes.titleweight':'bold','text.color':ink,'axes.labelcolor':ink,'xtick.color':ink,'ytick.color':ink,'axes.edgecolor':'#a9bdc7','axes.axisbelow':True})
r=json.load(open(OUT/'sensitivity_reference.json',encoding='utf-8'));s=r['summary'];c=r['config'];g=s['groups'];p=s['planning']
def group(p,l,b):return next(x for x in g if x['policy']==p and x['strength']==l and x['budget']==b)
def wins(ax,x,rows,col,label):
    y=np.array([q['win_rate'] for q in rows])*100;ci=np.array([q['ci'] for q in rows])*100
    ax.errorbar(x,y,yerr=np.vstack([y-ci[:,0],ci[:,1]-y]),fmt='o-',color=col,lw=2,capsize=4,label=label)
def base(a,title,x=None,y=None):
    a.set_title(title,loc='left',fontsize=12);a.grid(axis='y',alpha=.24)
    if x:a.set_xlabel(x)
    if y:a.set_ylabel(y)
fig,ax=plt.subplots(2,3,figsize=(16,9.2),layout='constrained')
fig.suptitle('ShuttleLab V2 | Tactical decision sensitivity',fontsize=21,fontweight='bold')
bs=[x['budget'] for x in p];ix=np.arange(3)
a=ax[0,0]
for key,col,name in [('mae',c1,'Candidate-value MAE'),('regret',c2,'Selection regret')]:
    y=np.array([x[key] for x in p])*100;sd=np.array([x[key+'_sd'] for x in p])*100
    a.errorbar(ix,y,yerr=sd,fmt='o-',color=col,capsize=4,lw=2,label=name)
a.set_xticks(ix,bs);base(a,'A  Accuracy of Monte Carlo planning','Rollouts / successor state','Error (percentage points)');a.set_ylim(bottom=0);a.legend(frameon=False,fontsize=9)
a=ax[0,1];y=np.array([x['seconds'] for x in p])*1000;sd=np.array([x['seconds_sd'] for x in p])*1000
a.bar(ix,y,color=[c4,c1,c3],width=.58,yerr=sd,capsize=4,ecolor=ink)
for i,v in enumerate(y):a.text(i,v+sd[i]+5,f'{v:.1f}',ha='center',fontsize=9)
a.set_xticks(ix,bs);base(a,'B  Full-state planning cost','Rollouts / successor state','Time (ms)');a.set_ylim(0,max(y+sd)*1.18)
a=ax[0,2];wins(a,ix,[group('Adaptive',1,b) for b in bs],c3,'Adaptive')
v=group('Attack',1,512);a.axhline(v['win_rate']*100,color=c2,ls='--',lw=1.5,label='Fixed attack')
a.axhspan(v['ci'][0]*100,v['ci'][1]*100,color=c2,alpha=.14)
a.set_xticks(ix,bs);a.set_ylim(0,100);base(a,'C  Budget and single-game win rate','Rollouts / successor state','P1 win (%)');a.legend(frameon=False,fontsize=9)
a=ax[1,0];levels=[0,.5,1,1.5,2]
for pol,col,label in [('Adaptive',c3,'Adaptive'),('Attack',c2,'Fixed attack')]:wins(a,levels,[group(pol,l,512) for l in levels],col,label)
a.set_xticks(levels);a.set_ylim(0,100);base(a,'D  Opponent intensity and game win rate','Opponent weight exponent α','P1 win (%)');a.legend(frameon=False,fontsize=9)
a=ax[1,1];d=[group('Adaptive',l,512)['paired_vs_fixed'] for l in levels];y=np.array([x['delta'] for x in d])*100;ci=np.array([x['ci'] for x in d])*100
a.axhline(0,color='#849aa5',ls='--');a.errorbar(levels,y,yerr=np.vstack([y-ci[:,0],ci[:,1]-y]),fmt='o-',color=c3,capsize=5,lw=2);a.set_xticks(levels);base(a,'E  Paired adaptive advantage','Opponent weight exponent α','Win difference (pp)')
a=ax[1,2];y=[group('Adaptive',1,b)['mean_search_ms'] for b in bs];bars=a.bar(ix,y,color=[c4,c1,c3],width=.58)
a.bar_label(bars,fmt='%.2f',padding=4);a.set_xticks(ix,bs);a.set_ylim(0,max(y)*1.18);base(a,'F  Average local decision cost','Rollouts / successor state','Search time (ms/decision)')
fig.supxlabel(f"{c['opponent']} opponent · {s['valid']} valid games · {c['games']} games / condition · {c['repeats']} repeats / budget · Model-conditional; C/D/E show 95% intervals; A/B mean ± SD",fontsize=10,color='#526c79')
fig.savefig(OUT/'sensitivity_overview.png',dpi=220,bbox_inches='tight',pad_inches=.22);plt.close(fig)
e=Engine();x=explain(e,0,'Attack',1,512,2026)
(OUT/'explanation_example.json').write_text(json.dumps(x,ensure_ascii=False,allow_nan=False,indent=2),encoding='utf-8')
fig,ax=plt.subplots(2,2,figsize=(14,9),layout='constrained')
fig.suptitle('ShuttleLab V2 | From opponent prediction to explainable tactical search',fontsize=19,fontweight='bold')
a=ax[0,0];pr=x['prediction'];xi=np.arange(6);w=.21
for i,(k,col,name) in enumerate([('markov',c4,'Markov'),('rf',c1,'RF (raw)'),('hybrid',c2,'Hybrid'),('predicted',c3,'Style-conditioned')]):
    a.bar(xi+(i-1.5)*w,[q[k]*100 for q in pr],width=w*.93,color=col,label=name)
a.set_xticks(xi,LABELS);base(a,'A  Opponent response prediction',None,'Conditional probability (%)');a.legend(frameon=False,fontsize=9,ncols=2)
a=ax[0,1];cand=x['candidates'][::-1];ys=np.arange(len(cand))
for j,z in enumerate(cand):
    v=z['score']*100;l,h=np.array(z['interval'])*100;col=c3 if z['strategy']==x['selected'] else c2 if z['strategy']=='Attack' else c4
    a.errorbar(v,j,xerr=[[max(0,v-l)],[max(0,h-v)]],fmt='o',color=col,capsize=3,lw=1.6)
    a.scatter(z['exact']*100,j,marker='D',s=20,color=ink,zorder=3)
a.set_yticks(ys,[z['strategy'] for z in cand]);base(a,'B  Candidate score (diamonds: Bellman audit)','P1 conditional rally-win probability (%)')
a=ax[1,0];acts=x['actions'];xi=np.arange(len(acts));w=.34
a.bar(xi-w/2,[z['baseline']*100 for z in acts],width=w,color=c2,label='Fixed attack')
a.bar(xi+w/2,[z['selected']*100 for z in acts],width=w,color=c3,label=x['selected'])
a.set_xticks(xi,[z['technique'] for z in acts]);base(a,'C  Response-policy redistribution',None,'Response probability (%)');a.legend(frameon=False,fontsize=9)
a=ax[1,1];ys=np.arange(len(acts));y=np.array([z['estimate'] for z in acts])*100;ci=np.array([z['interval'] for z in acts])*100
a.errorbar(y,ys,xerr=np.maximum(0,np.vstack([y-ci[:,0],ci[:,1]-y])),fmt='o',color=c1,capsize=4,lw=2,label='MC action value')
a.scatter([z['exact']*100 for z in acts],ys,marker='D',color=ink,s=26,label='Bellman audit')
a.set_yticks(ys,[z['technique'] for z in acts]);base(a,'D  Successor-state action values','P1 conditional rally-win probability (%)');a.legend(frameon=False,fontsize=9)
fig.supxlabel(f"Illustrative reachable state: P1 SERVE → predicted P2 {x['branch']['branch']} → P1 response · {x['selected']} · Seed 2026 · MC budget 512 · Approximate simultaneous action-level intervals",fontsize=10,color='#526c79')
fig.savefig(OUT/'explanation_overview.png',dpi=220,bbox_inches='tight',pad_inches=.22);plt.close(fig)
print('Figures generated from actual reference experiment and reproducible state search.')
