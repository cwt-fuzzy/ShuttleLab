"""Generate publication-style plots using saved actual experimental outcomes."""
import json
from pathlib import Path
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.colors import LinearSegmentedColormap
from matplotlib.ticker import PercentFormatter
ROOT=Path(__file__).resolve().parent
r=json.loads((ROOT/'results_v2_lab/reference.json').read_text(encoding='utf-8'))
s=r['summary'];c=r['config'];op=c['opponents'];pol=c['policies'];g={(x['opponent'],x['policy']):x for x in s['groups']}
colors=['#7B9AAB','#3585B8','#E2A34B','#709982','#159C8F']
plt.rcParams.update({'font.family':'DejaVu Sans','font.size':10.5,'axes.spines.top':False,'axes.spines.right':False,'axes.titleweight':'bold','axes.labelcolor':'#334957','xtick.color':'#334957','ytick.color':'#334957','text.color':'#192D3D','axes.edgecolor':'#B4C6CE','figure.facecolor':'white','axes.facecolor':'white'})
fig,ax=plt.subplots(2,2,figsize=(15.2,9.2),layout='constrained')
fig.suptitle('ShuttleLab V2 | Batch tactical experiments',fontsize=22,fontweight='bold')
# A heatmap
a=ax[0,0];v=np.array([[g[o,p]['win_rate'] for o in op] for p in pol])*100
cm=LinearSegmentedColormap.from_list('teal',['#E0E9F3','#5DA9B5','#087C75'])
im=a.imshow(v,cmap=cm,vmin=0,vmax=100,aspect='auto')
for i in range(len(pol)):
 for j in range(len(op)):a.text(j,i,f'{v[i,j]:.0f}%',ha='center',va='center',fontweight='bold',color='white' if v[i,j]>62 else '#183748',fontsize=13)
a.set_xticks(range(len(op)),op);a.set_yticks(range(len(pol)),pol);a.set_xlabel('Opponent style');a.set_title('A  Single-game win rate matrix',loc='left');a.spines[['left','bottom']].set_visible(False);fig.colorbar(im,ax=a,shrink=.8,pad=.025,label='P1 win (%)')
# B grouped errorbar
a=ax[0,1];xs=np.arange(len(op));w=.15
for i,p in enumerate(pol):
 y=np.array([g[o,p]['win_rate'] for o in op])*100
 ci=np.array([g[o,p]['ci'] for o in op])*100
 a.bar(xs+(i-2)*w,y,width=w*.9,color=colors[i],label=p)
 a.errorbar(xs+(i-2)*w,y,yerr=np.vstack([y-ci[:,0],ci[:,1]-y]),fmt='none',ecolor='#273F4D',capsize=3,lw=1)
a.axhline(50,color='#8498A3',ls='--',lw=1);a.set_ylim(0,100);a.set_xticks(xs,op);a.set_ylabel('P1 game win (%)');a.set_title('B  Win probabilities (95% Wilson CI)',loc='left');a.grid(axis='y',alpha=.23);a.set_axisbelow(True);a.legend(ncols=3,loc='upper center',fontsize=9,frameon=False)
# C paired difference AI vs baseline and fixed attack
a=ax[1,0];y=np.arange(len(op));offset=.15
for i,(p,col) in enumerate([('Markov','#3585B8'),('Attack','#E2A34B')]):
 d=[s['paired'][o+'|Adaptive|'+p] for o in op]
 v=np.array([z['delta'] for z in d])*100;ci=np.array([z['ci'] for z in d])*100
 a.errorbar(v,y+(i-.5)*2*offset,xerr=np.vstack([v-ci[:,0],ci[:,1]-v]),fmt='o',color=col,capsize=5,linewidth=2,markersize=7,label='vs '+p)
 for yi,vi,hi in zip(y+(i-.5)*2*offset,v,ci[:,1]):a.text(hi+1,yi,f'{vi:+.0f}',va='center',fontsize=10,color=col)
a.axvline(0,color='#8D9EAA',ls='--');a.set_yticks(y,op);a.invert_yaxis();a.set_xlim(-20,34);a.set_xlabel('Paired game-win difference (percentage points)');a.set_title('C  Adaptive strategy (95% paired bootstrap CI)',loc='left');a.legend(loc='lower right',frameon=False);a.grid(axis='x',alpha=.25)
# D aggregated distributions by policy
a=ax[1,1];x=np.arange(len(s['hist_labels']))
for i,p in enumerate(pol):
 h=sum(np.array(g[o,p]['histogram']) for o in op);a.plot(x,100*h/h.sum(),marker='o',lw=2.1,color=colors[i],label=p)
a.set_xticks(x,s['hist_labels']);a.set_xlabel('Strokes per rally');a.set_ylabel('Rally proportion (%)');a.set_title('D  Rally-length distribution, all opponents',loc='left');a.set_ylim(bottom=0);a.grid(axis='y',alpha=.25);a.legend(ncols=2,fontsize=9,frameon=False)
fig.supxlabel(f"{s['valid']:,} valid games · {s['points']:,} rallies · 100 games/group · MC budget 512/post-state · seed 2026–2125 · model-conditional",fontsize=11,color='#4A6475')
fig.savefig(ROOT/'results_v2_lab/reference_overview.png',dpi=210,bbox_inches='tight',pad_inches=.2)
