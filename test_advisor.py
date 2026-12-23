"""Regression tests for 4C: causal prediction/MC parity, inference gates, scenario isolation,
seeded budget experiment, actual persistence and API integration."""
import json,tempfile,time
from pathlib import Path
import numpy as np
from decision_engine import Engine,LABELS,STYLES,CANDIDATES
from live_engine import local_plan
from advisor_engine import *
from advisor_jobs import SensitivityManager
from lab_server import create_app

def wait(c,url,timeout=35):
    end=time.monotonic()+timeout;seq=[]
    while time.monotonic()<end:
        r=c.get(url);assert r.status_code==200
        x=r.json;seq.append(x['done'])
        if x['status'] in ('completed','cancelled','failed'):
            assert seq==sorted(seq);return x
        time.sleep(.05)
    raise AssertionError('timeout')

def main():
    e=Engine()
    for o in STYLES:
        for p in ['Markov','Balanced','Attack','Control']:
            assert np.array_equal(Scenario(e,o,1).policy(p,o),e.policy(p,o))
            assert np.array_equal(Scenario(e,o,2).policy(p,o)[e.cont_ids],e.policy(p,o)[e.cont_ids])
            assert np.allclose(Scenario(e,o,0).policy(p,o)[e.p2_ids],e.policy(p,'Balanced')[e.p2_ids])
    assert np.array_equal(Scenario(e,'Attack',2).events,e.events)
    # Cross-check explanation against the original live search with the very same seed.
    for o in STYLES:
        for state in [0,*[int(i) for i in e.p2_ids[20:50:9]]]:
            a=explain(e,state,o,1,128,2026)
            assert abs(sum(x['predicted'] for x in a['prediction'])-1)<1e-12
            assert all(x['predicted']==0 for x in a['prediction'] if not x['supported'])
            assert a['branch']['state']['hitter']==2
            if not a['branch']['can_plan']:continue
            d,q=local_plan(e,a['branch']['state']['id'],o,128,np.random.default_rng(2026))
            assert d['selected_strategy']==a['selected']
            assert d['candidate_win_probability']==a['decision']['candidate_win_probability']
            assert abs(sum(x['selected'] for x in a['actions'])-1)<1e-12
            assert sum(x['attempted'] for x in a['actions'])==a['decision']['rollouts']
            assert all(x['interval'][0]<=x['estimate']<=x['interval'][1] for x in a['actions'])
            assert a['exact_regret']>=-1e-12
            assert abs(sum(x['selected']*x['estimate'] for x in a['actions'])-a['selected_score'])<1e-12
            json.dumps(a,allow_nan=False)
    raw=json.loads((ROOT/'results_v2_lab/reference.json').read_text(encoding='utf-8'))
    rec=recommend(raw)
    assert [r['leader'] for r in rec['result']]==['Adaptive','Attack','Attack']
    assert all(r['common_n']==100 and r['quality']=='uncertain' for r in rec['result'])
    partial=dict(raw,status='running',games=raw['games'][:30]);assert all(x['quality']=='provisional' for x in recommend(partial)['result'])
    # Construct explicit discordant paired samples: not real data, test only.
    a=[dict(seed=i,initial_server=1,valid=True,p1_win=1) for i in range(40)]
    b=[dict(seed=i,initial_server=1,valid=True,p1_win=0) for i in range(40)]
    d=pair_evidence(a,b,10);assert d['delta']==1 and d['p_adjusted']<.05
    x=json.loads((OUT/'sensitivity_reference.json').read_text(encoding='utf-8'))
    assert x['status']=='completed' and x['kernel_sha256']==e.digest and x['summary']==sens_summary(x['rows'],x['config'])
    assert x['summary']['valid']==360 and x['summary']['planning_done']==15
    assert len(set(cond_key(q) for q in conditions()))==12
    # Verify center condition unchanged from base and shared paired seeds.
    center=[r for r in x['rows'] if r['kind']=='game' and r['policy']=='Adaptive' and r['strength']==1 and r['budget']==512][0]
    again=one_game(e,'Attack','Adaptive',512,center['seed'],center['initial_server']-1)
    assert all(again[k]==center[k] for k in again if not k.endswith('_ms'))
    with tempfile.TemporaryDirectory() as d:
        base=Path(d);app=create_app(e,job_dir=base/'lab',sens_dir=base/'sens');c=app.test_client()
        assert c.get('/').status_code==200 and c.get('/lab').status_code==200 and c.get('/advisor').status_code==200
        assert c.get('/api/advisor/recommendation/reference').status_code==200
        assert c.post('/api/advisor/explain',json={'state':0}).status_code==200
        for bad in [dict(state=-1),dict(state=0,budget=42),dict(state=0,branch='FOO'),dict(state=0,strength=3)]:
            assert c.post('/api/advisor/explain',json=bad).status_code==400
        for bad in [dict(games=0),dict(opponent='Balanced'),dict(repeats=0)]:
            assert c.post('/api/advisor/sensitivity',json=bad).status_code==400
        cfg=dict(games=2,repeats=2,opponent='Attack',seed=500)
        res=c.post('/api/advisor/sensitivity',json=cfg);assert res.status_code==202
        sid=res.json['id'];url='/api/advisor/sensitivity/'+sid
        assert c.post('/api/lab/jobs',json=dict(games=1)).status_code==409
        r=wait(c,url);assert r['status']=='completed' and r['done']==30 and r['summary']['valid']==24
        assert c.get(url+'/export/csv').status_code==200 and len(c.get(url+'/export/json').json['rows'])==30
        restored=SensitivityManager(e,base/'sens');assert restored.state()['latest']==sid and restored.snapshot(sid)['done']==30
        r=c.post('/api/advisor/sensitivity',json=dict(games=100,repeats=10));sid=r.json['id'];url='/api/advisor/sensitivity/'+sid
        assert c.post(url+'/cancel',json={}).status_code==200
        r=wait(c,url);assert r['status']=='cancelled' and r['done']<r['total']
    print('PASS: policy parity, prediction support, local MC parity, exact paired evidence, actual 360-game sensitivity, API/task/reload/cancellation/export.')
if __name__=='__main__':main()
