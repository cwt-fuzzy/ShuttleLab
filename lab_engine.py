"""4A: paired-seed batch badminton experiments on the Stage 3D model.

No trajectories or metadata are generated; those RNG streams are independent of
the match outcome. The adaptive policy calls the very same local MC search used
by the live server on every P1 response. Each completed game is an observation.
"""
from collections import Counter, defaultdict
from pathlib import Path
import argparse, hashlib, json, math, time
import numpy as np
from decision_engine import Engine, LABELS, STYLES, POLICIES, ANCHOR, CAP
from live_engine import BUDGETS, local_plan

ROOT=Path(__file__).resolve().parent
OUT=ROOT/'results_v2_lab'
SCHEMA='shuttlelab-lab-v1'
DEFAULT={'opponents':list(STYLES),'policies':list(POLICIES),'games':100,'budget':512,'seed':2026,'service':'Alternate'}
HIST_BINS=[1,5,9,13,17,25,41,151]
HIST_LABELS=['1–4','5–8','9–12','13–16','17–24','25–40','41–150']
class Cancelled(Exception):pass

def validate_config(d):
    if not isinstance(d,dict) or set(d)-set(DEFAULT):raise ValueError('Invalid experiment configuration')
    c=DEFAULT|d
    for key,allowed in [('opponents',STYLES),('policies',POLICIES)]:
        v=c[key]
        if not isinstance(v,list) or not v or not all(isinstance(x,str) and x in allowed for x in v) or len(set(v))!=len(v):
            raise ValueError('Choose at least one valid opponent and strategy, without duplicates')
        c[key]=[x for x in allowed if x in v]
    if type(c['games']) is not int or not 1<=c['games']<=300:raise ValueError('Games per group: 1 to 300')
    if type(c['seed']) is not int or not 0<=c['seed']<=2**32-c['games']:raise ValueError('Seed range must fit unsigned 32 bit')
    if type(c['budget']) is not int or c['budget'] not in BUDGETS:raise ValueError('Budget must be 128, 512 or 2048')
    if c['service'] not in ('Alternate','P1','P2'):raise ValueError('Invalid initial server')
    return c

def group_key(opp,policy):return opp+'|'+policy

def one_game(e,opp,policy,budget,seed,initial_server,stop=lambda:False,fixed_q=None):
    """Equivalent to LiveMatch given P1 initial service and identical seed;
    samples outcomes in the same order and uses the same independent streams.
    Only nonessential visual metadata and per-stroke JSON copies are omitted.
    """
    rng,_,plan_rng=[np.random.default_rng(s) for s in np.random.SeedSequence(seed).spawn(3)]
    qfixed=fixed_q if fixed_q is not None else e.policy(ANCHOR if policy=='Adaptive' else policy,opp)
    score=[0,0];server=initial_server
    lengths=[];tech=np.zeros((2,len(LABELS)),np.int32)
    search_count=rollouts=capped=0;search_ms=0.;decisions=Counter()
    t=time.perf_counter();reason=None
    while True:
        if stop():raise Cancelled()
        idx=e.starts[server]
        for n in range(1,CAP+1):
            if stop():raise Cancelled()
            h=int(e.hitter[idx]);out=int(rng.choice(3,p=e.events[idx]))
            if out:
                score[out-1]+=1;server=out-1;lengths.append(n);break
            if n==CAP:
                reason='rally_cap';break
            if h==1 and policy=='Adaptive':
                try:
                    dec,q=local_plan(e,idx,opp,budget,plan_rng)
                except RuntimeError:
                    reason='unresolved_planning';break
                search_count+=1;rollouts+=dec['rollouts'];capped+=dec['capped_rollouts'];search_ms+=dec['planning_ms']
                decisions[dec['selected_strategy']]+=1
            else:q=qfixed[idx]
            j=int(rng.choice(len(LABELS),p=q))
            if e.markov[idx,j]<=0:raise AssertionError('Unsupported action')
            tech[1-h,j]+=1;idx=int(e.next[idx,j])
        if reason:break
        if (max(score)>=21 and abs(score[0]-score[1])>=2) or max(score)>=30:break
    valid=reason is None
    return dict(opponent=opp,policy=policy,seed=seed,initial_server=initial_server+1,valid=valid,reason=reason,
      p1=score[0],p2=score[1],p1_win=int(score[0]>score[1]) if valid else None,
      rallies=len(lengths),strokes=sum(lengths),lengths=lengths,tech=tech.tolist(),searches=search_count,
      rollouts=rollouts,capped_rollouts=capped,search_ms=search_ms,wall_ms=(time.perf_counter()-t)*1000,
      decisions=dict(decisions))

def wilson(k,n):
    if not n:return [None,None]
    z=1.959963984540054;p=k/n;d=1+z*z/n
    c=(p+z*z/(2*n))/d;r=z*math.sqrt(p*(1-p)/n+z*z/(4*n*n))/d
    return [max(0.,c-r),min(1.,c+r)]

def group_stats(rows,opp,policy,target):
    valid=[r for r in rows if r['valid']];n=len(valid)
    wins=sum(r['p1_win'] for r in valid);points=sum(r['p1'] for r in valid)
    rallies=sum(r['rallies'] for r in valid);strokes=sum(r['strokes'] for r in valid)
    lengths=[x for r in valid for x in r['lengths']]
    margins=[r['p1']-r['p2'] for r in valid]
    tech=np.array([r['tech'] for r in valid],dtype=int).sum(0).tolist() if n else [[0]*len(LABELS) for _ in range(2)]
    dec=Counter()
    for r in valid:dec.update(r['decisions'])
    searches=sum(r['searches'] for r in rows)
    return dict(opponent=opp,policy=policy,target=target,attempted=len(rows),n=n,invalid=len(rows)-n,wins=wins,
       win_rate=wins/n if n else None,ci=wilson(wins,n),mean_margin=float(np.mean(margins)) if n else None,
       margin_quartiles=np.quantile(margins,[.25,.5,.75]).tolist() if n else [None]*3,
       mean_rallies=rallies/n if n else None,mean_length=strokes/rallies if rallies else None,
       point_share=points/rallies if rallies else None,points=rallies,strokes=strokes,
       histogram=np.histogram(lengths,bins=HIST_BINS)[0].tolist(),tech=tech,decisions=dict(dec),
       searches=searches,rollouts=sum(r['rollouts'] for r in rows),capped_rollouts=sum(r['capped_rollouts'] for r in rows),
       mean_search_ms=sum(r['search_ms'] for r in rows)/searches if searches else None)

def matched(a,b):
    # Each seed is an independent game-pair. Bootstrap at the seed level, not the rally/stroke level.
    x={r['seed']:r['p1_win'] for r in a if r['valid']}
    y={r['seed']:r['p1_win'] for r in b if r['valid']}
    keys=sorted(x.keys()&y.keys());n=len(keys)
    if not n:return dict(n=0,delta=None,ci=[None,None])
    d=np.array([x[k]-y[k] for k in keys])
    # Nonparametric percentile bootstrap of the paired differences.
    # Because d takes only -1/0/+1, multinomial sampling is exactly equivalent to resampling pairs.
    counts=np.array([(d==-1).sum(),(d==0).sum(),(d==1).sum()])
    rng=np.random.default_rng(73411)
    sample=rng.multinomial(n,counts/n,size=2000)
    vals=(sample[:,2]-sample[:,0])/n
    return dict(n=n,delta=float(d.mean()),ci=np.quantile(vals,[.025,.975]).tolist() if n>=10 else [None,None])

def summarize(rows,c):
    groups=defaultdict(list)
    for r in rows:groups[group_key(r['opponent'],r['policy'])].append(r)
    stats=[group_stats(groups[group_key(o,p)],o,p,c['games']) for o in c['opponents'] for p in c['policies']]
    pairs={}
    for o in c['opponents']:
        for a in c['policies']:
            for b in c['policies']:
                if a!=b:pairs[f'{o}|{a}|{b}']=matched(groups[group_key(o,a)],groups[group_key(o,b)])
    return dict(groups=stats,paired=pairs,attempted=len(rows),valid=sum(r['valid'] for r in rows),
                invalid=sum(not r['valid'] for r in rows),points=sum(g['points'] for g in stats),strokes=sum(g['strokes'] for g in stats),
                rollouts=sum(g['rollouts'] for g in stats),searches=sum(g['searches'] for g in stats),
                capped_rollouts=sum(g['capped_rollouts'] for g in stats),hist_labels=HIST_LABELS)

def run_experiment(e,c,on_game=lambda row:None,stop=lambda:False):
    """Interleave policies within each seed so partial results cover all groups."""
    c=validate_config(c)
    q={(o,p):e.policy(ANCHOR if p=='Adaptive' else p,o) for o in c['opponents'] for p in c['policies']}
    for i in range(c['games']):
        seed=c['seed']+i
        server=i%2 if c['service']=='Alternate' else int(c['service']=='P2')
        for opp in c['opponents']:
            for policy in c['policies']:
                if stop():raise Cancelled()
                row=one_game(e,opp,policy,c['budget'],seed,server,stop,q[opp,policy])
                on_game(row)

def export_result(path,e,c,rows,elapsed,status='completed'):
    payload=dict(schema=SCHEMA,kernel_sha256=e.digest,config=c,status=status,elapsed_seconds=elapsed,
                 summary=summarize(rows,c),games=rows,note='Model-conditional simulation. Paired seeds; 21 points, lead 2, cap 30; unresolved games excluded from estimates.')
    path=Path(path);path.parent.mkdir(parents=True,exist_ok=True)
    tmp=path.with_suffix('.tmp');tmp.write_text(json.dumps(payload,ensure_ascii=False,separators=(',',':'),allow_nan=False),encoding='utf-8');tmp.replace(path)
    return payload

def main():
    parser=argparse.ArgumentParser();parser.add_argument('--games',type=int,default=100)
    parser.add_argument('--budget',type=int,default=512);parser.add_argument('--seed',type=int,default=2026)
    parser.add_argument('--output',default=str(OUT/'reference.json'))
    args=parser.parse_args()
    c=validate_config(dict(games=args.games,budget=args.budget,seed=args.seed));e=Engine()
    rows=[];t=time.perf_counter();total=c['games']*len(c['opponents'])*len(c['policies'])
    def add(r):
        rows.append(r)
        if len(rows)%75==0 or len(rows)==total:print(f'{len(rows)}/{total} games, {time.perf_counter()-t:.1f}s',flush=True)
    status='completed'
    try:run_experiment(e,c,add)
    except KeyboardInterrupt:status='cancelled'
    result=export_result(args.output,e,c,rows,time.perf_counter()-t,status)
    print({k:result['summary'][k] for k in ['attempted','valid','invalid','strokes','rollouts']},flush=True)
if __name__=='__main__':main()
