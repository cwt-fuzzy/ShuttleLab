# -*- coding: utf-8 -*-
"""Reproduce Stage 3A: independent tactical policy experiments and 3D interface export."""
from decision_engine import *
import argparse
import pandas as pd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

OUT=ROOT/'results_v2_decision'
EVAL_SEEDS=[7301,7302,7303,7304,7305]
PLAN_SEED=4101
BUDGETS=[128,512,2048]
PLAN_REPEATS=[4101,4102,4103]
COLORS=['#9BAFBB','#4388B5','#E1A24B','#7A9F91','#148C80']
SHORT=['Markov','Balanced','Attack','Control','Adaptive']
CN={'Balanced':'均衡','Attack':'进攻','Control':'控制','Adaptive':'智能决策','Markov':'马尔可夫',
    'NET focus':'网前球侧重','LIFT focus':'挑球侧重','CLEAR focus':'高远球侧重',
    'ATTACK focus':'攻击球侧重','DROP focus':'吊球侧重','DRIVE focus':'平抽侧重'}

def plots(d):
    plt.rcParams.update({'font.family':'DejaVu Sans','axes.spines.top':False,'axes.spines.right':False,
                         'font.size':10,'axes.titleweight':'bold','text.color':'#203646',
                         'axes.labelcolor':'#203646','axes.edgecolor':'#b8cbd4',
                         'xtick.color':'#526775','ytick.color':'#526775','savefig.facecolor':'white'})
    s=pd.DataFrame(d['summary']);u=pd.DataFrame(d['usage']);sens=pd.DataFrame(d['sensitivity'])
    fig,ax=plt.subplots(2,2,figsize=(13,8.5),layout='constrained')
    x=np.arange(3);w=.145
    for j,p in enumerate(POLICIES):
        r=s[s.policy==p].set_index('opponent').loc[STYLES]
        dx=(j-2)*w
        ax[0,0].bar(x+dx,100*r.rally_mean,w,yerr=100*r.rally_sd,capsize=2,color=COLORS[j],label=p)
        ax[0,0].scatter(x+dx,100*r.exact_rally,s=9,color='#263746',zorder=4)
        ax[0,1].bar(x+dx,100*r.game_mean,w,yerr=100*r.game_sd,capsize=2,color=COLORS[j],label=p)
    for a,title,ylabel in [(ax[0,0],'A  Rally win probability','P1 rally win (%)'),(ax[0,1],'B  Single-game win probability','P1 game win (%)')]:
        a.set_xticks(x,STYLES);a.set_ylim(0,100);a.axhline(50,color='#84939a',ls='--',lw=1)
        a.set_xlabel('Opponent style');a.set_ylabel(ylabel);a.set_title(title,loc='left');a.grid(axis='y',alpha=.18);a.set_axisbelow(True)
    ax[0,0].legend(ncol=3,fontsize=8,loc='upper center',bbox_to_anchor=(.5,.88),frameon=False);ax[0,0].text(.02,.96,'Dots: exact model values; bars: MC mean ± SD',transform=ax[0,0].transAxes,va='top',fontsize=8)
    used=u.groupby(['opponent','candidate']).count_used.sum().unstack(fill_value=0).reindex(index=STYLES,columns=CANDIDATES,fill_value=0)
    share=used.div(used.sum(1),axis=0);bottom=np.zeros(3)
    palette=['#a2b3bd','#e1a24b','#70a192','#386e9b','#6aaac8','#9ba7d0','#d4774b','#b1c277','#138f86']
    for j,c in enumerate(CANDIDATES):
        if not used[c].sum():continue
        ax[1,0].bar(x,100*share[c],bottom=bottom,color=palette[j],label=c,width=.59)
        bottom+=100*share[c].to_numpy()
    ax[1,0].set_xticks(x,STYLES);ax[1,0].set_ylim(0,100);ax[1,0].set_ylabel('Executed decisions (%)')
    ax[1,0].set_title('C  Adaptive response selection',loc='left');ax[1,0].legend(fontsize=8,ncol=2,loc='upper center',bbox_to_anchor=(.5,-.1))
    dyn=s[s.policy=='Adaptive'].set_index('opponent').loc[STYLES]
    fix=s[s.policy=='Attack'].set_index('opponent').loc[STYLES]
    gain=100*(dyn.exact_rally-fix.exact_rally)
    ax[1,1].bar(x,gain,color='#148C80',width=.52)
    for j,v in enumerate(gain):ax[1,1].text(j,v+max(.008,abs(v)*.06),f'{v:+.2f} pp',ha='center',fontweight='bold')
    ax[1,1].set_xticks(x,STYLES);ax[1,1].axhline(0,color='#84939a',lw=1)
    m=max(.15,max(abs(gain))*.30);ax[1,1].set_ylim(min(0,gain.min())-m,max(0,gain.max())+m)
    ax[1,1].set_ylabel('Exact within-model difference (pp)');ax[1,1].set_title('D  Adaptive vs fixed attack',loc='left');ax[1,1].grid(axis='y',alpha=.18)
    fig.suptitle('ShuttleLab V2 | Dynamic tactical decision experiments',fontsize=17,fontweight='bold')
    for ext in ['png','pdf']:fig.savefig(OUT/f'decision_policy_comparison.{ext}',dpi=200)
    plt.close(fig)
    fig,ax=plt.subplots(2,2,figsize=(13,8.5),layout='constrained')
    for j,opp in enumerate(STYLES):
        r=sens[sens.opponent==opp]
        for a,col in [(ax[0,0],'mc_mae'),(ax[0,1],'mean_selection_regret')]:
            q=r.groupby('budget')[col].agg(['mean','std'])
            a.errorbar(q.index,100*q['mean'],yerr=100*q['std'],marker='o',capsize=3,label=opp,color=[COLORS[1],COLORS[2],COLORS[4]][j])
        q=r.groupby('budget').exact_adaptive_rally.agg(['mean','std'])
        ref=float(fix.loc[opp,'exact_rally'])
        ax[1,0].errorbar(q.index,100*(q['mean']-ref),yerr=100*q['std'],marker='o',capsize=3,label=opp,color=[COLORS[1],COLORS[2],COLORS[4]][j])
    for a,title,ylabel in [(ax[0,0],'A  MC candidate value error','Mean absolute error (pp)'),
                             (ax[0,1],'B  Response selection regret','Mean regret (pp)'),
                             (ax[1,0],'C  Planning-budget sensitivity','Exact gain vs fixed attack (pp)')]:
        a.set_xscale('log',base=2);a.set_xticks(BUDGETS,[str(x) for x in BUDGETS]);a.set_xlabel('Rollouts per post-response state')
        a.set_ylabel(ylabel);a.set_title(title,loc='left');a.grid(alpha=.2);a.legend(fontsize=8)
    ex=d['example'];vals=ex['decision']['candidate_win_probability'];selected=ex['decision']['selected_strategy']
    ordered=sorted(vals,key=vals.get)
    ax[1,1].barh(ordered,[100*vals[k] for k in ordered],color=['#148C80' if k==selected else '#a4bcc9' for k in ordered])
    ax[1,1].set_xlim(0,100);ax[1,1].set_xlabel('Estimated P1 rally win (%)')
    for j,k in enumerate(ordered):ax[1,1].text(100*vals[k]+.5,j,f'{100*vals[k]:.1f}',va='center',fontsize=8)
    ax[1,1].set_title(f"D  Example decision: {ex['state']}",loc='left')
    fig.suptitle('ShuttleLab V2 | Monte Carlo decision validation',fontsize=17,fontweight='bold')
    for ext in ['png','pdf']:fig.savefig(OUT/f'decision_planning_validation.{ext}',dpi=200)
    plt.close(fig)

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--quick',action='store_true',help='smoke test with fewer evaluation trials; outputs separate test directory')
    args=parser.parse_args()
    global OUT
    if args.quick:OUT=ROOT/'results_v2_decision_quick'
    OUT.mkdir(exist_ok=True)
    nr=200 if args.quick else 20000
    ng=10 if args.quick else 400
    t0=time.perf_counter()
    e=Engine();plans={};sens=[]
    print(f'加载阶段二训练核: {e.ns} 个可达状态, {len(e.cont_ids)} 个P1决策状态',flush=True)
    print('规划与评估随机种子分离；固定 RF 融合权重 0.35',flush=True)
    for opp in STYLES:
        for budget in BUDGETS:
            for seed in PLAN_REPEATS:
                p=e.planning(opp,budget,seed)
                q=e.policy('Adaptive',opp,p['choice'])
                metrics=summary_plan(p)
                metrics.pop('choice_counts')
                sens.append({**metrics,'exact_adaptive_rally':float(e.exact(q)[e.starts].mean())})
                if budget==2048 and seed==PLAN_SEED:plans[opp]=p
        print(f'规划完成: {CN[opp]}对手, 主方案 {plans[opp]["rollouts"]:,} 次分层回合推演',flush=True)
    repeats=[];summary=[];usage=[];shot_rows=[];decision_rows=[];fixed_rows=[]
    for opp in STYLES:
        p=plans[opp]
        # Strong fixed-candidate diagnostic: no evaluation draw used to select or tune the adaptive plan.
        for j,c in enumerate(CANDIDATES):
            q=e.policy('Attack',opp);q[e.cont_ids]=e.candidate[j,e.cont_ids]
            fixed_rows.append({'opponent':opp,'candidate':c,'exact_rally':float(e.exact(q)[e.starts].mean())})
        for i in e.cont_ids:
            row={'opponent':opp,'state':key_of(e.states[i]),'support_count':int(e.support_n[i]),'count_source':e.source[i],
                 'selected':CANDIDATES[int(p['choice'][i])]}
            row.update({z:float(v) for z,v in zip(CANDIDATES,p['scores'][i])})
            decision_rows.append(row)
        for pol in POLICIES:
            q=e.policy(pol,opp,p['choice'])
            exact=e.exact(q)[e.starts]
            for seed in EVAL_SEEDS:
                initial=np.tile(e.starts,nr//2)
                w,l,stat,caps=e.resolved_trials(initial,q,np.random.default_rng(seed),True)
                g,gcaps=e.single_games(q,np.random.default_rng(seed+10000),ng)
                assert stat['shots'].sum()==l.sum()-len(l)
                r={'opponent':opp,'policy':pol,'seed':seed,'rallies':len(w),'games':ng,
                   'rally_win':float(np.mean(w==0)),'game_win':float(np.mean(g[:,0]>g[:,1])),
                   'mean_length':float(l.mean()),'p1_serve_win':float(np.mean(w[::2]==0)),
                   'p2_serve_p1_win':float(np.mean(w[1::2]==0)),
                   'capped_rally_attempts':caps,'capped_game_attempts':gcaps}
                repeats.append(r)
                for j,z in enumerate(LABELS):
                    for h in (0,1):shot_rows.append({'opponent':opp,'policy':pol,'seed':seed,'player':h+1,'type':z,'count':int(stat['shots'][h,j])})
                if pol=='Adaptive':
                    counts=np.bincount(p['choice'][e.cont_ids],weights=stat['decision_visits'][e.cont_ids],minlength=len(CANDIDATES))
                    for j,z in enumerate(CANDIDATES):usage.append({'opponent':opp,'seed':seed,'candidate':z,'count_used':int(counts[j])})
            rr=pd.DataFrame([r for r in repeats if r['opponent']==opp and r['policy']==pol])
            summary.append({'opponent':opp,'policy':pol,'rally_mean':float(rr.rally_win.mean()),'rally_sd':float(rr.rally_win.std()),
                            'game_mean':float(rr.game_win.mean()),'game_sd':float(rr.game_win.std()),
                            'mean_length':float(rr.mean_length.mean()),'exact_rally':float(exact.mean()),
                            'exact_p1_serve':float(exact[0]),'exact_p2_serve':float(exact[1])})
            print(f'{CN[opp]}对手 | {CN[pol]}: 回合 {rr.rally_win.mean():.2%} | 单局 {rr.game_win.mean():.2%} | Bellman {exact.mean():.2%}',flush=True)
    for fname,rows in [('policy_repeats',repeats),('policy_summary',summary),('planning_sensitivity',sens),('decision_usage',usage),
                       ('shot_counts',shot_rows),('state_decisions',decision_rows),('fixed_candidate_diagnostic',fixed_rows)]:
        pd.DataFrame(rows).to_csv(OUT/(fname+'.csv'),index=False,encoding='utf-8-sig')
    # Full model state/action contract and reproducible actual game traces, for Stage 3B.
    dump(OUT/'decision_policy.json',e.export_policy(plans))
    games={}
    for j,opp in enumerate(STYLES):
        trace=e.trace_game(opp,'Adaptive',6101+j,plans[opp]);dump(OUT/f'game_trace_{opp.lower()}.json',trace);games[opp]=trace
    ex=next(ev for r in games['Control']['rallies'] for ev in r['strokes'] if 'decision' in ev)
    # Lookup-time microbenchmark; not the time of running Monte Carlo at every stroke.
    t=time.perf_counter()
    for _ in range(500):
        for i in e.cont_ids: _=plans['Balanced']['choice'][i]
    lookup_us=(time.perf_counter()-t)*1e6/(500*len(e.cont_ids))
    d={'protocol':{'schema':SCHEMA,'quick':args.quick,'blend':MIX,'anchor':ANCHOR,'planning_seed':PLAN_SEED,'planning_budget':2048,
                   'evaluation_seeds':EVAL_SEEDS,'rallies_per_seed':nr,'games_per_seed':ng,'score_rule':'21 points, win by 2, cap 30',
                   'kernel_sha256':e.digest,'kernel_training_rallies':565,'kernel_training_matches':8,
                   'heldout_matches_not_reused_for_planning':3,'opponent_styles':STYLES,'candidates':CANDIDATES,
                   'note':'Model-conditional interventions only; point win probabilities are not real-world causal estimates.'},
        'states':e.ns,'decision_states':len(e.cont_ids),'plans':{k:summary_plan(v) for k,v in plans.items()},
        'summary':summary,'repeats':repeats,'sensitivity':sens,'usage':usage,'fixed_candidate_diagnostic':fixed_rows,
        'example':ex,'trace_results':{k:v['score_final'] for k,v in games.items()},'cached_lookup_microseconds':lookup_us}
    d['elapsed_seconds']=time.perf_counter()-t0
    dump(OUT/'decision_results.json',d);plots(d)
    print(f'完成! 结果目录: {OUT}\n规划、评估、事件导出总用时 {d["elapsed_seconds"]:.1f} 秒',flush=True)
    print('说明：模拟收益属于模型内场景，不等于真实比赛中的因果收益。',flush=True)

if __name__=='__main__':main()
