"""4C scientific reasoning on the exact same Stage 3D prediction/transition model.
Recommendation is descriptive and evidence-gated; state explanation uses the live planner.
Sensitivity scenarios vary P2 style weights only, keeping P1 policy and transition events fixed.
"""
from collections import defaultdict
from itertools import combinations
from pathlib import Path
from statistics import NormalDist
import argparse, json, math, time
import numpy as np
from decision_engine import Engine, LABELS, STYLES, POLICIES, CANDIDATES, WEIGHTS, ANCHOR, key_of, phase
from live_engine import local_plan, BUDGETS
from lab_engine import one_game, group_stats, matched, Cancelled, wilson

ROOT=Path(__file__).resolve().parent
OUT=ROOT/'results_v2_advisor'
SCHEMA='shuttlelab-advisor-v1'
LEVELS=(0.,.5,1.,1.5,2.)
SENS_DEFAULT=dict(opponent='Attack',games=30,seed=46001,repeats=5)
MIN_PAIRS=30

def check_seed(seed,n=1):
    if type(seed) is not int or not 0<=seed<=2**32-n:raise ValueError('随机种子必须为有效无符号整数')
    return seed

class Scenario(Engine):
    def __init__(self,base,opponent,strength=1.):
        self.__dict__.update(base.__dict__)
        if opponent not in STYLES or not isinstance(strength,(int,float)) or not 0<=strength<=2:raise ValueError('Invalid opponent style or intensity')
        self.opponent=opponent;self.strength=float(strength)
        self.opp_weights=WEIGHTS[STYLES.index(opponent)]**strength
        self.opp_style=self.reweight(self.hybrid,self.opp_weights)
    def policy(self,ours,opp,choice=None):
        if opp!=self.opponent:raise ValueError('Scenario mismatch')
        q=super().policy(ours,opp,choice)
        q[self.p2_ids]=self.opp_style[self.p2_ids]
        return q

def pair_rows(a,b):
    # Same independent seed and initial service; ignore invalid/unresolved games.
    x={(r['seed'],r['initial_server']):r['p1_win'] for r in a if r['valid']}
    y={(r['seed'],r['initial_server']):r['p1_win'] for r in b if r['valid']}
    keys=sorted(x.keys()&y.keys())
    return np.asarray([x[k]-y[k] for k in keys],dtype=int)

def pair_evidence(a,b,m):
    # Conservative finite-sample bound on E[X-Y] with Hoeffding inequality, X-Y in [-1,1].
    # Simultaneous Bonferroni coverage across all pre-defined pairwise comparisons for this opponent.
    d=pair_rows(a,b);n=len(d)
    if not n:return dict(n=0,delta=None,ci=[None,None],bootstrap=[None,None],positive=0,negative=0,ties=0)
    delta=float(d.mean())
    # Exact McNemar-style binomial sign test of discordant outcomes, conditional on n discordant.
    pos=int((d==1).sum());neg=int((d==-1).sum());disc=pos+neg
    p=min(1.,2*sum(math.comb(disc,k) for k in range(min(pos,neg)+1))/2**disc) if disc else 1.
    # Nonparametric paired CI is exploratory. Bonferroni-adjusted two-sided exact p controls familywise type I.
    boot=matched(a,b)['ci'] # lab seeds paired with identical known initial service
    rad=math.sqrt(2*math.log(2*max(1,m)/.05)/n)
    return dict(n=n,delta=delta,ci=[max(-1.,delta-rad),min(1.,delta+rad)],bootstrap=boot,
        positive=pos,negative=neg,ties=n-disc,p_adjusted=min(1.,p*max(1,m)))

def recommend(result):
    """Only compare common valid paired seeds for fairness, rank by common-pair win rates.
    Avoid automatic 'AI wins' conclusions. Family-adjusted exact paired tests gate statements.
    """
    cfg=result['config'];status=result['status'];allrows=result['games'];out=[]
    for opp in cfg['opponents']:
        groups={p:[r for r in allrows if r['opponent']==opp and r['policy']==p] for p in cfg['policies']}
        pool={p:{(r['seed'],r['initial_server']):r for r in rows if r['valid']} for p,rows in groups.items()}
        # Complete-case pairing across every selected policy, so all winner rankings are comparable.
        common=sorted(set.intersection(*(set(v) for v in pool.values()))) if pool else []
        n=len(common);m=len(groups)*(len(groups)-1)//2
        paired={p:[pool[p][k] for k in common] for p in groups}
        ranked=[]
        for p,rows in paired.items():
            k=sum(r['p1_win'] for r in rows)
            ranked.append(dict(policy=p,n=n,wins=k,win_rate=k/n if n else None,ci=wilson(k,n),
              margin=float(np.mean([r['p1']-r['p2'] for r in rows])) if n else None,
              mean_search_ms=(sum(r['search_ms'] for r in rows)/sum(r['searches'] for r in rows)) if sum(r['searches'] for r in rows) else None))
        # Stable tie ordering preserves configured policy order; show all ties rather than inventing a winner.
        ranked.sort(key=lambda r:-(r['win_rate'] if r['win_rate'] is not None else -1))
        leader=ranked[0]['policy'] if n else None
        for row in ranked:
            row['vs_leader']=pair_evidence(paired[leader],paired[row['policy']],m) if leader and row['policy']!=leader else None
        comparisons=[r['vs_leader'] for r in ranked[1:] if r['vs_leader']]
        # Exact tests approve only positive differences with multiplicity correction; no inference while running.
        sufficiently_complete=status=='completed' and n>=MIN_PAIRS and n==cfg['games'] and len(groups)>1
        established=(sufficiently_complete and all(d['delta']>0 and d['p_adjusted']<.05 for d in comparisons))
        shortlist=[r['policy'] for r in ranked if n and (r['policy']==leader or not sufficiently_complete or
                      not (r['vs_leader']['delta']>0 and r['vs_leader']['p_adjusted']<.05))]
        if not n:quality='empty'
        elif len(groups)==1:quality='single'
        elif status!='completed':quality='provisional'
        elif n<MIN_PAIRS or n!=cfg['games']:quality='insufficient'
        elif established:quality='supported'
        else:quality='uncertain'
        out.append(dict(opponent=opp,leader=leader,quality=quality,common_n=n,target=cfg['games'],ranked=ranked,
                        shortlist=shortlist,comparisons=m,excluded=cfg['games']-n))
    return dict(source_status=status,config=cfg,result=out,min_pairs=MIN_PAIRS,
                note='同一对手的完全配对种子排名；双侧精确 McNemar 检验经 Bonferroni 校正全部策略对比较。95% Wilson 区间仅描述单策略。运行中、未全配对或不足30局不作稳定优势结论。')

def state_record(e,i):
    p,c,n,h=e.states[i]
    return dict(id=int(i),key=key_of(e.states[i]),previous=p,current=c,stroke=n,phase=phase(n),hitter=h+1,
                support=int(e.support_n[i]),source=e.source[i],terminal=dict(zip(('continue','p1_win','p2_win'),map(float,e.events[i]))))

def list_states(e):
    # More supported contexts first, all valid P1-to-P2 contexts accessible.
    return [state_record(e,int(i)) for i in sorted(e.p2_ids,key=lambda i:(-e.support_n[i],int(i)))]

def explain(e,state,opp='Attack',strength=1.,budget=512,seed=2026,branch=None):
    if type(state) is not int or state not in e.p2_ids:raise ValueError('请选择有效的P1刚击球状态')
    if type(budget) is not int or budget not in BUDGETS:raise ValueError('无效MC预算')
    check_seed(seed)
    s=Scenario(e,opp,strength)
    pred=s.opp_style[state];allowed=np.flatnonzero(pred>0)
    if branch is None:j=int(np.argmax(pred))
    else:
        if branch not in LABELS or LABELS.index(branch) not in allowed:raise ValueError('所选分支无训练支持')
        j=LABELS.index(branch)
    post=int(e.next[state,j]);sr=state_record(e,post)
    probs=[dict(technique=z,markov=float(e.markov[state,k]),rf=float(e.rf[state,k]),hybrid=float(e.hybrid[state,k]),
                predicted=float(pred[k]),supported=bool(e.markov[state,k]>0)) for k,z in enumerate(LABELS)]
    response=dict(state=sr,branch=LABELS[j],branch_probability=float(pred[j]),conditional=True,can_plan=bool(e.events[post,0]>0))
    result=dict(schema=SCHEMA,kernel_sha256=e.digest,opponent=opp,strength=strength,budget=budget,seed=seed,
                state=state_record(e,state),prediction=probs,branch=response,weights=dict(zip(LABELS,map(float,s.opp_weights))),
                mix=e.mix,anchor=ANCHOR)
    if not response['can_plan']:return result
    dec,q=local_plan(s,post,opp,budget,np.random.default_rng(seed),detail=True)
    exact=s.exact(s.policy(ANCHOR,opp))
    exact_scores=np.sum(s.candidate[:,post]*exact[s.next[post]],axis=1)
    # Simultaneous Wilson intervals for per-action binomial proportions, approximate Bonferroni coverage.
    # Candidate scores and their pairwise contrasts are linear combinations of the same action estimates.
    acts=list(dec['action_samples']);zcrit=NormalDist().inv_cdf(1-.05/(2*len(acts)))
    lo=np.zeros(6);hi=np.zeros(6);v=np.zeros(6);actions=[]
    for z in acts:
        k=LABELS.index(z);a=dec['action_samples'][z];n=a['resolved'];p=a['wins']/n
        d=1+zcrit*zcrit/n;center=(p+zcrit*zcrit/(2*n))/d
        rad=zcrit*math.sqrt(p*(1-p)/n+zcrit*zcrit/(4*n*n))/d
        lo[k]=max(0.,center-rad);hi[k]=min(1.,center+rad);v[k]=p
        actions.append(dict(technique=z,**a,estimate=p,interval=[lo[k],hi[k]],
                exact=float(exact[s.next[post,k]]),baseline=float(s.candidate[STYLES.index(ANCHOR),post,k]),selected=float(q[k])))
    chosen=CANDIDATES.index(dec['selected_strategy']);anchor_i=STYLES.index(ANCHOR)
    weights=s.candidate[:,post];scores=weights@v
    cand=[]
    for k,name in enumerate(CANDIDATES):
        w=weights[k];diff=weights[chosen]-w
        low=float(np.maximum(diff,0)@lo+np.minimum(diff,0)@hi)
        high=float(np.maximum(diff,0)@hi+np.minimum(diff,0)@lo)
        cand.append(dict(strategy=name,score=float(scores[k]),interval=[float(w@lo),float(w@hi)],
             exact=float(exact_scores[k]),delta_to_selected=float(scores[chosen]-scores[k]),
             selected_advantage_interval=[low,high],distribution=dict(zip(LABELS,map(float,w)))))
    cand.sort(key=lambda c:(-c['score'],c['strategy']))
    anchor_row=next(x for x in cand if x['strategy']==ANCHOR)
    result.update(decision=dec,actions=actions,candidates=cand,selected=dec['selected_strategy'],
        selected_score=float(scores[chosen]),anchor_score=float(scores[anchor_i]),gain=float(scores[chosen]-scores[anchor_i]),
        gain_interval=anchor_row['selected_advantage_interval'],exact_regret=float(exact_scores.max()-exact_scores[chosen]),
        exact_best=CANDIDATES[int(np.argmax(exact_scores))],
        supported_advantage=all(x['selected_advantage_interval'][0]>0 for x in cand if x['strategy']!=dec['selected_strategy']),
        note='条件于回合继续及选定对手动作，分层MC预测得分概率；后续P1固定进攻。候选策略共用样本，区间按动作级Bonferroni Wilson传播，系近似蒙特卡洛区间。Bellman值仅用于事后审计。')
    return result

def sensitivity_config(raw):
    if not isinstance(raw,dict) or set(raw)-set(SENS_DEFAULT):raise ValueError('无效敏感性实验配置')
    c=SENS_DEFAULT|raw
    if c['opponent'] not in ('Attack','Control'):raise ValueError('请选择进攻型或控制型对手（均衡型强度恒定）')
    if type(c['games']) is not int or not 2<=c['games']<=100:raise ValueError('每条件2–100局')
    if type(c['repeats']) is not int or not 2<=c['repeats']<=10:raise ValueError('规划重复数2–10')
    check_seed(c['seed'],c['games'])
    return c

def conditions():
    # One-factor-at-a-time axes; shared center evaluated exactly once.
    return [dict(policy='Attack',strength=x,budget=512) for x in LEVELS]+[
        dict(policy='Adaptive',strength=x,budget=512) for x in LEVELS]+[
        dict(policy='Adaptive',strength=1.,budget=b) for b in BUDGETS if b!=512]

def cond_key(r):return f"{r['policy']}|{float(r['strength']):.1f}|{r['budget']}"

def total_units(c):return len(conditions())*c['games']+len(BUDGETS)*c['repeats']

def run_sensitivity(e,c,on_row=lambda r:None,stop=lambda:False):
    c=sensitivity_config(c);opp=c['opponent'];sc={x:Scenario(e,opp,x) for x in LEVELS}
    # All reachable P1 decision contexts, repeated stratified planning. Exact values are audit only.
    for k in range(c['repeats']):
      for b in BUDGETS:
        if stop():raise Cancelled()
        seed=int(np.random.SeedSequence([c['seed'],9001,k]).generate_state(1)[0])
        p=sc[1.].planning(opp,b,seed)
        on_row(dict(kind='planning',budget=b,repeat=k+1,seed=seed,mae=p['mc_mae'],regret=p['mean_selection_regret'],
            seconds=p['planning_seconds'],rollouts=p['rollouts'],capped=p['capped_rollouts'],states=len(e.cont_ids)))
    q={cond_key(x):sc[x['strength']].policy(ANCHOR if x['policy']=='Adaptive' else x['policy'],opp) for x in conditions()}
    for i in range(c['games']):
      for x in conditions():
        if stop():raise Cancelled()
        r=one_game(sc[x['strength']],opp,x['policy'],x['budget'],c['seed']+i,i%2,stop,q[cond_key(x)])
        on_row(dict(kind='game',**r,strength=x['strength'],budget=x['budget']))

def sens_summary(rows,c):
    games=[r for r in rows if r['kind']=='game'];planning=[r for r in rows if r['kind']=='planning']
    pstats=[]
    for b in BUDGETS:
        a=[r for r in planning if r['budget']==b];p=dict(budget=b,n=len(a))
        for k in ['mae','regret','seconds','rollouts','capped']:
            v=[r[k] for r in a];p[k]=float(np.mean(v)) if v else None;p[k+'_sd']=float(np.std(v,ddof=1)) if len(v)>1 else None
        pstats.append(p)
    lookup=defaultdict(list)
    for r in games:lookup[cond_key(r)].append(r)
    stats=[]
    for x in conditions():
        a=lookup[cond_key(x)];g=group_stats(a,c['opponent'],x['policy'],c['games'])
        b=lookup[cond_key(dict(policy='Attack',strength=x['strength'],budget=512))]
        stats.append(dict(**g,strength=x['strength'],budget=x['budget'],paired_vs_fixed=matched(a,b) if x['policy']=='Adaptive' else None,
                          mean_wall_ms=float(np.mean([r['wall_ms'] for r in a])) if a else None))
    return dict(planning=pstats,groups=stats,attempted=len(games),valid=sum(r['valid'] for r in games),
                rollouts=sum(r['rollouts'] for r in games)+sum(r['rollouts'] for r in planning),
                searches=sum(r['searches'] for r in games),planning_done=len(planning),
                capped=sum(r['capped_rollouts'] for r in games)+sum(r['capped'] for r in planning))

def write_sensitivity(path,e,c,rows,elapsed,status='completed'):
    x=dict(schema=SCHEMA,kernel_sha256=e.digest,config=c,status=status,elapsed_seconds=elapsed,
           summary=sens_summary(rows,c),rows=rows)
    path=Path(path);path.parent.mkdir(parents=True,exist_ok=True)
    tmp=path.with_suffix('.tmp');tmp.write_text(json.dumps(x,ensure_ascii=False,allow_nan=False,separators=(',',':')),encoding='utf-8');tmp.replace(path)
    return x

def main():
    p=argparse.ArgumentParser();p.add_argument('--games',type=int,default=30);p.add_argument('--repeats',type=int,default=5)
    p.add_argument('--opponent',choices=['Attack','Control'],default='Attack');p.add_argument('--seed',type=int,default=46001)
    p.add_argument('--output',default=str(OUT/'sensitivity_reference.json'));a=p.parse_args()
    c=sensitivity_config(dict(games=a.games,repeats=a.repeats,opponent=a.opponent,seed=a.seed));e=Engine();t=time.perf_counter();rows=[]
    def add(r):
        rows.append(r)
        if len(rows)%12==0 or len(rows)==total_units(c):print(f'{len(rows)}/{total_units(c)} units, {time.perf_counter()-t:.1f}s',flush=True)
    status='completed'
    try:run_sensitivity(e,c,add)
    except KeyboardInterrupt:status='cancelled'
    x=write_sensitivity(a.output,e,c,rows,time.perf_counter()-t,status)
    print(x['status'],x['summary']['valid'],x['summary']['rollouts'],flush=True)
if __name__=='__main__':main()
