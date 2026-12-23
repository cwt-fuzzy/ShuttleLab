"""4E. Analyse committed strokes only. Never draw new random numbers during review."""
from collections import Counter
from functools import lru_cache
from statistics import mean
import math
import numpy as np
from decision_engine import CANDIDATES, LABELS, ANCHOR, STYLES, key_of, CAP
from live_engine import config_of, SCHEMA
from score_rules import award, game_over
from opponent_model import MODES, initial, observe, forecast, continuation, to_dict

def check(condition, message='记录中的动作、状态或计数不一致'):
    if not condition:
        raise ValueError(message)

def terminal(a,b):
    return game_over([a,b])

def avg(xs):
    return mean(xs) if xs else None

def top(p):
    return sorted(LABELS,key=lambda k:-p[k])

def probability(p,keys=LABELS,unit=True):
    check(set(p)==set(keys) and all(type(x) in (int,float) and 0<=x<=1 for x in p.values()))
    if unit: check(abs(sum(p.values())-1)<1e-7)
    return [p[k] for k in keys]

@lru_cache(maxsize=12)
def anchor(e,opp):
    # Evaluation under the continuation used by live MC. Values are independent of MC draws.
    return e.exact(e.policy(ANCHOR,opp))

def scoring_model(service):
    @lru_cache(None)
    def chance(a,b,h):
        if terminal(a,b):return float(a>b)
        p=service[h-1]
        return p*chance(a+1,b,1)+(1-p)*chance(a,b+1,2)
    return chance

def analyse(e,t):
    check(t.get('schema')==SCHEMA,'请导入 4D 或 4E 的三维比赛 JSON')
    check(t['kernel_sha256']==e.digest,'比赛和当前模型指纹不一致')
    check(t.get('game_over') is True and t.get('score_final') and not t.get('invalid_reason'),
          '只接受有效完整单局。请打完比赛后重新导出。')
    check(type(t['seed']) is int and 0<=t['seed']<2**32)
    check(t['config']==config_of(t['config']))
    model=t.get('opponent_model','known')
    check(model in MODES)
    belief=initial();observations=0;previous=None;belief_curve=[]
    rs=t['rallies']
    check(21<=len(rs)<=59)
    score=[0,0]; server=t['initial_server'];check(server in (1,2))
    tech=[Counter(),Counter()];zones=[[0]*9 for _ in (1,2)]
    service=[[0,0],[0,0]];streak=[0,0];run=0;last=0
    perf={k:[] for k in ['Markov','Hybrid','Style']}
    confusion=[[0]*6 for _ in LABELS]
    rows=[];decisions=[];switches=opportunities=0
    configs=Counter();profiles={};opps=set();nshots=rolls=0
    for i,r in enumerate(rs,1):
        check(r['rally']==i and not terminal(*score) and r['score_before']==score and r['server']==server,'发球顺序或比分不连续')
        win=r['winner'];seq=r['strokes'];check(win in (1,2) and 1<=len(seq)<=CAP)
        idx=e.starts[server-1];shots=[];prior=None;rd=[]
        for j,s in enumerate(seq,1):
            h=int(e.hitter[idx])+1;k=s['type'];c=config_of(s['config']);opp=c['opponent']
            check(s['config']==c and s['stroke']==j and s['hitter']==h and s['state']==key_of(e.states[idx]) and k==e.states[idx][1])
            if model=='infer' and h==2 and j>1 and k in LABELS:
                belief=observe(e,belief,previous,k);observations+=1
                belief_curve.append(dict(r=i,j=j,actual_style=seq[j-2]['config']['opponent'],belief=to_dict(belief)))
            if 'opponent_model' in t:
                check(s['opponent_model']==model and s['observations']==observations)
                check(np.allclose(probability(s['style_belief'],STYLES),belief,rtol=0,atol=1e-10))
            configs[(opp,c['policy'],c['budget'])]+=1;opps.add(opp)
            if opp not in profiles:
                val=anchor(e,opp)
                profiles[opp]=scoring_model(tuple(float(val[z]) for z in e.starts))
            zone=s['sampled_metadata']['zone']
            if type(zone) is int and 1<=zone<=9:
                if j>1:zones[h-1][zone-1]+=1
            else:zone=None
            if j>1:tech[h-1][k]+=1
            nxt=j<len(seq);nshots+=1
            ev=dict(j=j,h=h,k=k,zone=zone,state=s['state'],support=int(e.support_n[idx]),opp=opp,policy=c['policy'],budget=c['budget'])
            if model=='infer':ev['belief']=to_dict(belief)
            shots.append(ev)
            check(s['outcome']==('continue' if nxt else 'P'+str(win)))
            if not nxt:
                check('decision' not in s and 'opponent_prediction' not in s and e.events[idx,win]>0)
                point=award(score,win,h)
                if 'opponent_model' in t:
                    check(s['point_award']==r['point_award']==point,'终止判定与加分记录不一致')
                ev['point_award']=point
                continue
            actual=seq[j]['type'];check(actual in LABELS and actual==s['sampled_next_type'])
            ai=LABELS.index(actual);q=s['executed_next_distribution']
            qa=probability(q);check(q[actual]>0 and e.markov[idx,ai]>0)
            ev.update(actual=actual,probs=qa)
            check(np.allclose(probability(s['markov_next']),e.markov[idx]) and
                  np.allclose(probability(s['baseline_hybrid_next']),e.hybrid[idx]),'预测分布与当前状态不一致')
            if h==1:
                pred=s['opponent_prediction']
                check('decision' not in s)
                check(np.allclose(probability(pred),forecast(e,idx,belief) if model=='infer' else qa,rtol=0,atol=1e-10))
                ev['probs']=probability(pred)
                ev['executed_probs']=qa
                check(np.allclose(qa,e.style[STYLES.index(opp),idx]))
                for metric,p in [('Markov',s['markov_next']),('Hybrid',s['baseline_hybrid_next']),('Style',pred)]:
                    a=probability(p);order=top(p)
                    perf[metric].append((int(order[0]==actual),int(actual in order[:2]),sum((x-(m==ai))**2 for m,x in enumerate(a))))
                confusion[ai][LABELS.index(top(pred)[0])]+=1
                ev['prediction']=top(pred)[0]
            elif c['policy']=='Adaptive':
                d=s['decision'];pick=d['selected_strategy'];ci=CANDIDATES.index(pick)
                samples=d['action_samples'];check(set(samples)=={z for z,p in zip(LABELS,e.markov[idx]) if p>0})
                vals=np.zeros(6)
                for z,a in samples.items():
                    check(all(type(a[x]) is int for x in ['wins','resolved','attempted']) and 0<=a['wins']<=a['resolved']<=a['attempted']==c['budget'] and a['resolved']>0)
                    vals[LABELS.index(z)]=a['wins']/a['resolved']
                scores=probability(d['candidate_win_probability'],CANDIDATES,False)
                check(np.allclose(e.candidate[:,idx]@vals,scores,rtol=0,atol=1e-9) and max(scores)-scores[ci]<1e-9)
                check(np.allclose(qa,e.candidate[ci,idx]) and d['rollouts']==len(samples)*c['budget'])
                exact=e.candidate[:,idx]@(e.exact(continuation(e,belief)) if model=='infer' else anchor(e,opp))[e.next[idx]]
                base=CANDIDATES.index(ANCHOR)
                x=dict(r=i,j=j,pick=pick,mc=scores,exact=exact.tolist(),gain=scores[ci]-scores[base],
                       audit=float(exact[ci]-exact[base]),regret=float(max(exact)-exact[ci]),
                       best=CANDIDATES[int(np.argmax(exact))],draws=d['rollouts'],move=actual)
                ev['decision']=x;rd.append(x);decisions.append(x);rolls+=d['rollouts']
                if prior is not None:
                    switches+=int(prior!=pick);opportunities+=1
                prior=pick
            else:
                check('decision' not in s and s['fixed_policy']==c['policy'])
                check(np.allclose(qa,e.policy(c['policy'],opp)[idx]))
                prior=None
            previous=idx
            idx=int(e.next[idx,ai])
        a,b=score;fn=profiles[shots[0]['opp']]
        leverage=fn(a+1,b,1)-fn(a,b+1,2)
        service[server-1][1]+=1;service[server-1][0]+=int(server==win)
        run=run+1 if win==last else 1;last=win;streak[win-1]=max(run,streak[win-1])
        score[win-1]+=1;check(score==r['score_after'])
        rows.append(dict(i=i,server=server,winner=win,score=score.copy(),before=[a,b],length=len(seq),shots=shots,
                         searches=len(rd),leverage=leverage,run=run,regret=max((x['regret'] for x in rd),default=None)))
        server=win
    check(terminal(*score),'比赛尚未达到终局')
    if 'opponent_model' in t:
        check(t['observations']==observations and np.allclose(probability(t['style_belief'],STYLES),belief,rtol=0,atol=1e-10))
    check(score==t['score_final']==t['score'] and t['total_shots']==nshots and t['searches']==len(decisions) and t['total_rollouts']==rolls)
    stats=[]
    for metric,vs in perf.items():
        stats.append(dict(model=metric,n=len(vs),top1=avg([x[0] for x in vs]),top2=avg([x[1] for x in vs]),brier=avg([x[2] for x in vs])))
    grouped=[]
    for name,n in Counter(x['pick'] for x in decisions).most_common():
        subset=[x for x in decisions if x['pick']==name]
        grouped.append(dict(name=name,n=n,audit=avg([x['audit'] for x in subset]),regret=avg([x['regret'] for x in subset])))
    critical=max(rows,key=lambda r:r['leverage'])
    longest=max(rows,key=lambda r:r['length'])
    worst=max(decisions,key=lambda x:x['regret'],default=None)
    dep=t.get('deployment')
    source=dep.get('source') if dep else None
    check(not dep or (dep['mode'] in ('replay','independent') and isinstance(source,str)))
    check(c==t['config'])
    if dep:check(dep['config']==t['config'] and dep['seed']==t['seed'] and dep['kernel_sha256']==e.digest and len(configs)==1)
    # Separate response events from unique rallies. The same rally can contribute
    # several responses, so we never attribute a point to every shot in it.
    responses=[]
    for k in ['SERVE',*LABELS]:
        vs=[(r['i'],s) for r in rows for s in r['shots'] if s['h']==2 and s['k']==k and 'actual' in s]
        if not vs: continue
        ds=[s['decision'] for _,s in vs if 'decision' in s]
        w=max(ds,key=lambda d:d['regret'],default=None)
        responses.append(dict(incoming=k,count=len(vs),rallies=len(set(i for i,s in vs)),
            replies=[sum(s['actual']==u for _,s in vs) for u in LABELS],
            ai=len(ds),regret=avg([d['regret'] for d in ds]),
            target=[w['r'],w['j']] if w else [vs[0][0],vs[0][1]['j']]))
    phases=[]
    for u in range(3):
        part=rows[u*len(rows)//3:(u+1)*len(rows)//3]
        shots=[s for r in part for s in r['shots'] if s['h']==1 and s['j']>1]
        phases.append(dict(start=part[0]['i'],end=part[-1]['i'],wins=sum(r['winner']==1 for r in part),
                           length=avg([r['length'] for r in part]),p1=len(shots),attack=sum(s['k']=='ATTACK' for s in shots)))
    return dict(opponent_model=model,belief_curve=belief_curve,observations=observations,responses=responses,phases=phases,score=score,seed=t['seed'],first=t['initial_server'],kernel=e.digest,source=source,
                configs=[dict(opp=o,policy=p,budget=b,count=n) for (o,p,b),n in configs.items()],
                labels=LABELS,candidates=CANDIDATES,rows=rows,shots=nshots,searches=len(decisions),rolls=rolls,
                tech=[[c[k] for k in LABELS] for c in tech],zones=zones,streak=streak,service=service,
                prediction=stats,confusion=confusion,groups=grouped,switches=switches,pairs=opportunities,
                gain=avg([x['gain'] for x in decisions]),audit=avg([x['audit'] for x in decisions]),
                regret=avg([x['regret'] for x in decisions]),critical=critical['i'],longest=longest['i'],worst=worst,
                replay=(t.get('replay_audit') or {}).get('status'),mode=dep['mode'] if dep else 'free')
