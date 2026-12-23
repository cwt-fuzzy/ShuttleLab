"""Stage 3D regression and latency checks; run python test_live.py."""
import json, csv, time
from pathlib import Path
from statistics import median
import numpy as np
from live_server import create_app
from live_engine import LiveMatch, local_plan, config_of, BUDGETS
from decision_engine import Engine, STYLES, CANDIDATES, LABELS, ANCHOR

ROOT=Path(__file__).resolve().parent
def valid_event(e, ev):
    idx=next(i for i,s in enumerate(e.states) if f'{s[0]}|{s[1]}|{s[2]}|{s[3]+1}'==ev['state'])
    assert ev['hitter']==e.hitter[idx]+1
    assert np.allclose(list(ev['terminal_probabilities'].values()),e.events[idx])
    if ev['outcome']=='continue':
        q=np.array(list(ev['executed_next_distribution'].values()))
        assert abs(q.sum()-1)<1e-9 and not np.any(q[e.markov[idx]==0]>0)
        assert q[LABELS.index(ev['sampled_next_type'])]>0
        c=ev['config']
        if 'decision' in ev:
            d=ev['decision'];scores=d['candidate_win_probability']
            assert len(scores)==9 and abs(scores[d['selected_strategy']]-max(scores.values()))<1e-10
            assert np.allclose(q,e.candidate[CANDIDATES.index(d['selected_strategy']),idx])
            assert d['rollouts']==d['post_states']*c['budget']
        else:
            policy=ANCHOR if c['policy']=='Adaptive' else c['policy']
            assert np.allclose(q,e.policy(policy,c['opponent'])[idx])
    else:assert ev['next_hitter'] is None
    return idx

def semantic(x):
    if isinstance(x,dict):return {k:semantic(v) for k,v in x.items() if not k.endswith('_ms')}
    if isinstance(x,list):return [semantic(v) for v in x]
    return x

def main():
    e=Engine()
    result=[]
    engine_tests=0
    for name in STYLES:
      for budget in BUDGETS:
        m=LiveMatch(e,2026,{'opponent':name,'budget':budget})
        times=[];search=[];regrets=[];t=time.perf_counter()
        vexact=e.exact(e.policy(ANCHOR,name))
        while not m.game_over:
            prior=m.pending.copy()
            s=m.advance({})
            ev=s['rally']['strokes'][-1]
            idx=valid_event(e,ev)
            assert all(ev[k]==v for k,v in prior.items())
            times.append(s['last']['compute_ms'])
            if 'decision' in ev:
                search.append(s['last']['search_ms'])
                d=ev['decision']
                ex=e.candidate[:,idx] @ vexact[e.next[idx]]
                regrets.append(float(max(ex)-ex[CANDIDATES.index(d['selected_strategy'])]))
            if s['pending']:
                assert s['pending']['type']==ev['sampled_next_type']
                assert s['pending']['hitter']==3-ev['hitter']
                assert s['pending']['stroke']==ev['stroke']+1
                assert s['score']==s['rally']['score_before']
            else:
                r=s['rally']
                p=r['score_before'].copy();p[r['winner']-1]+=1
                assert p==s['score']==r['score_after']
                if not m.game_over:
                    nxt=m.next_rally()
                    assert nxt['rally']['server']==r['winner'] and nxt['rally']['score_before']==p
            engine_tests+=1
        row=dict(opponent=name,budget_per_state=budget,rallies=len(m.rallies),strokes=m.total_shots,
                 searches=m.searches,rollouts=m.total_rollouts,score_p1=m.score[0],score_p2=m.score[1],
                 step_median_ms=round(median(times),4),step_p95_ms=round(float(np.percentile(times,95)),4),
                 search_median_ms=round(median(search),4),search_p95_ms=round(float(np.percentile(search,95)),4),
                 mean_regret_pp=round(100*np.mean(regrets),6),seconds=round(time.perf_counter()-t,3))
        result.append(row);print(row,flush=True)
    # The same seed and intervention sequence must reproduce every probability and sampled event.
    a,b=(LiveMatch(e,8861,{}) for _ in range(2))
    for i in range(80):
        if a.pending is None:
            assert b.pending is None
            if a.game_over:break
            a.next_rally();b.next_rally()
        config={'policy':['Adaptive','Attack','Balanced','Control','Markov'][i%5], 'opponent':STYLES[i%3], 'budget':BUDGETS[i%3]}
        x,y=a.advance(config),b.advance(config)
        valid_event(e,x['rally']['strokes'][-1])
        assert semantic(x)==semantic(y)
    # Real Flask route test (no browser dependency): creation, duplicate protection,
    # one-step mutation, invalid parameters, independent sessions, export and score.
    app=create_app(e);c=app.test_client()
    assert c.get('/').status_code==200
    assert c.get('/api/health').json['kernel_sha256']==e.digest
    start=c.post('/api/match',json={'seed':2026,'config':{'budget':2048}}).json
    url='/api/match/'+start['session']
    assert start['revision']==0 and start['total_shots']==0 and len(start['rally']['strokes'])==0
    first=c.post(url,json={'action':'step','revision':0,'config':{}}).json
    assert first['revision']==1 and first['total_shots']==1
    assert c.post(url,json={'action':'step','revision':0}).status_code==409
    assert c.post(url,json={'action':'step','revision':1,'config':{'budget':129}}).status_code==400
    assert c.get(url).json['total_shots']==1
    second=c.post(url,json={'action':'step','revision':1,'config':{'opponent':'Control','budget':128}}).json
    assert second['total_shots']==2 and second['config']['opponent']=='Control'
    assert c.get(url+'/export').status_code==200
    other=c.post('/api/match',json={'seed':123}).json
    assert other['session']!=start['session'] and other['total_shots']==0
    assert c.get(url).json['total_shots']==2
    out=ROOT/'results_v2_live';out.mkdir(exist_ok=True)
    with (out/'latency_and_correctness.csv').open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(result[0]));w.writeheader();w.writerows(result)
    (out/'validation.json').write_text(json.dumps({'status':'PASS','games':len(result),'verified_strokes':engine_tests,
        'kernel_sha256':e.digest,'tests':['empirical support','probability conservation','candidate optimality',
        'alternation','causal pending response','score and service rules','seeded interventions','HTTP revision protection','session isolation','export'],
        'measurements':result},ensure_ascii=False,indent=2),encoding='utf-8')
    print('PASS:',engine_tests,'strokes; 9 complete games; API and reproducibility checks',flush=True)
if __name__=='__main__':main()
