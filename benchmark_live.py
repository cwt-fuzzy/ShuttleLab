"""Matched-state latency and numerical accuracy benchmark for Stage 3D.
Uses 24 reachable P2-hit states, the same three seeds in each condition.
Run python benchmark_live.py (matplotlib is only needed to draw the figure).
"""
from pathlib import Path
import csv
import numpy as np
from decision_engine import Engine, STYLES, CANDIDATES, ANCHOR
from live_engine import local_plan,BUDGETS

def main():
    e=Engine()
    ids=e.cont_ids[np.linspace(0,len(e.cont_ids)-1,24,dtype=int)]
    raw=[];summary=[]
    for opp in STYLES:
        v=e.exact(e.policy(ANCHOR,opp))
        for n in BUDGETS:
            rows=[]
            for idx in ids:
                score=e.candidate[:,idx] @ v[e.next[idx]]
                for seed in (2026,2027,2028):
                    dec,_=local_plan(e,int(idx),opp,n,np.random.default_rng(seed))
                    estimates=np.array(list(dec['candidate_win_probability'].values()))
                    row=dict(opponent=opp,state=int(idx),seed=seed,budget=n,rollouts=dec['rollouts'],
                             compute_ms=dec['planning_ms'],mae_pp=float(100*np.mean(np.abs(estimates-score))),
                             regret_pp=float(100*(score.max()-score[CANDIDATES.index(dec['selected_strategy'])])))
                    rows.append(row);raw.append(row)
            summary.append(dict(opponent=opp,budget=n,n=len(rows),
                                median_ms=float(np.median([r['compute_ms'] for r in rows])),
                                p95_ms=float(np.percentile([r['compute_ms'] for r in rows],95)),
                                mean_mae_pp=float(np.mean([r['mae_pp'] for r in rows])),
                                mean_regret_pp=float(np.mean([r['regret_pp'] for r in rows]))))
    out=Path(__file__).resolve().parent/'results_v2_live';out.mkdir(exist_ok=True)
    for file,rows in [('matched_state_raw.csv',raw),('matched_state_summary.csv',summary)]:
        with (out/file).open('w',encoding='utf-8-sig',newline='') as f:
            w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
    for s in summary:print(s)
    try:
        import matplotlib
        matplotlib.use('Agg')
        import matplotlib.pyplot as plt
        plt.rcParams.update({'font.size':10,'axes.spines.top':False,'axes.spines.right':False,'axes.titleweight':'bold','axes.labelcolor':'#334155','text.color':'#132939'})
        fig,axs=plt.subplots(1,3,figsize=(13,4.1),layout='constrained')
        colors=['#2b85a4','#e19c43','#299c89']
        for opp,col in zip(STYLES,colors):
            rows=[r for r in summary if r['opponent']==opp]
            x=np.arange(3)
            axs[0].plot(x,[r['median_ms'] for r in rows],marker='o',lw=2,color=col,label=opp)
            axs[0].plot(x,[r['p95_ms'] for r in rows],marker='.',ls='--',lw=1,color=col,alpha=.7)
            axs[1].plot(x,[r['mean_mae_pp'] for r in rows],marker='o',lw=2,color=col)
            axs[2].plot(x,[r['mean_regret_pp'] for r in rows],marker='o',lw=2,color=col)
        for a,title,y in zip(axs,['A  Local planning latency','B  Candidate value error','C  Selection regret'],['Planning time (ms)','Mean absolute error (pp)','Mean regret (pp)']):
            a.set_title(title,loc='left');a.set_xticks(range(3),list(map(str,BUDGETS)));a.set_xlabel('Rollouts per post-response state');a.set_ylabel(y);a.set_ylim(bottom=0);a.grid(axis='y',alpha=.2)
        axs[0].legend(frameon=False,fontsize=9);axs[0].text(.05,.83,'Solid: median\nDashed: 95th percentile',transform=axs[0].transAxes,fontsize=8,color='#52697b')
        fig.suptitle('ShuttleLab V2 | Online decision latency and precision',fontsize=15,fontweight='bold')
        fig.savefig(out/'live_planning_benchmark.png',dpi=240,bbox_inches='tight')
        plt.close(fig)
    except ImportError:
        print('Matplotlib unavailable; CSV files saved.')
if __name__=='__main__':main()
