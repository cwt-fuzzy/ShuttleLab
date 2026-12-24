"""Repeatable Online API checks. No real account, no network, no private data."""
import json, time, concurrent.futures
from copy import deepcopy
from pathlib import Path
import numpy as np
from online_server import create_app, app, CHUNK
from live_engine import LiveMatch
from score_rules import award,game_over

class Clock:
    def __init__(self): self.t=100.
    def __call__(self): return self.t
    def add(self,n=1.): self.t+=n

cfg={'opponent':'Attack','policy':'Adaptive','budget':128}
def post(c,state,clock,action='finish',config=cfg):
    clock.add()
    return c.post('/api/match/'+state['session'],json={'revision':state['revision'],'action':action,'config':config})

def normalize(t):
    def strip(o):
        if isinstance(o,dict):return {k:strip(v) for k,v in o.items() if k not in ('archive','archive_error','planning_ms','compute_ms','search_ms')}
        if isinstance(o,list):return [strip(v) for v in o]
        return o
    return strip(t['rallies'])

def full(c,s,clock,config=cfg):
    n=0;times=[]
    while not s['game_over']:
        old=s['revision'];t=time.perf_counter()
        r=post(c,s,clock,config=config);times.append((time.perf_counter()-t)*1000)
        assert r.status_code==200,r.json
        s=r.json;assert 1<=s['revision']-old<=CHUNK;n+=1
        assert n<100
    assert not s['invalid_reason'],s['invalid_reason']
    trace=c.get('/api/match/'+s['session']+'/export').json
    count=0;score=[0,0]
    for r in trace['rallies']:
        w=r['winner'];h=r['strokes'][-1]['hitter'];a=award(score,w,h)
        assert r['point_award']==a and r['score_after']==a['score_after']
        score=a['score_after'];count+=len(r['strokes'])
    assert game_over(score) and score==trace['score_final'] and count==trace['total_shots']
    assert trace['searches']>0
    return s,trace,times

def run():
    clk=Clock();a=create_app(clock=clk);c=a.test_client();b=a.test_client()
    for u in ['/','/home','/lab','/research','/validation','/review/online-example','/review/switch-example','/report/experiment/reference','/api/health','/online-assets/replay.js']:
        res=c.get(u);assert res.status_code==200,(u,res.status_code)
    assert 'HttpOnly' in c.get('/').headers.get('Set-Cookie','') or c.get_cookie('shuttlelab_online').http_only
    assert c.get_cookie('shuttlelab_online').same_site=='Strict'
    assert c.post('/api/match',json={},headers={'Origin':'https://not-shuttlelab.example'}).status_code==403
    assert c.post('/api/match',data='abc',content_type='text/plain').status_code==415
    assert c.post('/api/match',data='{"x":"'+('a'*5000)+'"}',content_type='application/json').status_code==413
    for bad in [{'config':{'budget':2048}},{'seed':-1},{'config':{'policy':'Bad'}},{'initial_server':True}]:
        assert c.post('/api/match',json=bad).status_code==400
    assert c.post('/api/review/import',json={}).status_code in (404,405)
    assert c.post('/api/lab/jobs',json={}).status_code==404
    s=c.post('/api/match',json={'seed':2027,'config':cfg,'opponent_model':'infer'}).json
    sid=s['session'];u='/api/match/'+sid
    assert b.get(u).status_code==404
    assert b.post(u,json={'revision':s['revision'],'action':'step'}).status_code==404
    assert b.get(u+'/export').status_code==404
    assert b.get('/review/'+sid).status_code==404
    assert b.get('/api/review/'+sid+'/trace').status_code==404
    assert b.get('/api/review/'+sid+'/animation').status_code==404
    assert sid not in b.get('/home').get_data(as_text=True)
    s1=post(c,s,clk,'step').json
    stale=c.post(u,json={'revision':0,'action':'step','config':cfg})
    assert stale.status_code==409 and stale.json['revision']==s1['revision']
    assert c.get(u).json['revision']==s1['revision']
    assert c.post(u,json={'revision':s1['revision'],'action':'step','config':{'budget':2048}}).status_code==400
    s,trace,times=full(c,s1,clk)
    direct=LiveMatch(a.extensions['online_records'][sid].match.e,2027,cfg,opponent_model='infer')
    while not direct.game_over:
        if direct.pending is None:direct.next_rally()
        direct.advance(cfg)
    assert normalize(trace)==normalize(direct.export())
    assert c.get('/api/review/'+sid).json['score']==s['score']
    assert c.get('/review/'+sid+'?download').status_code==200
    assert c.get('/api/review/'+sid+'/animation').status_code==200
    assert b.get('/api/review/'+sid).status_code==404
    assert b.get('/review/'+sid+'?download').status_code==404
    # Independent browser with same seed: exact replay and independent revision.
    s2=b.post('/api/match',json={'seed':2027,'config':cfg,'opponent_model':'infer'}).json
    s2,t2,tb=full(b,s2,clk)
    assert normalize(t2)==normalize(trace)
    assert s2['session']!=sid
    mini=c.post('/api/online/experiment',json={'opponent':'Balanced','games':1,'seed':2026})
    assert mini.status_code==200,mini.json
    assert mini.json['summary']['attempted']==2 and mini.json['status']=='completed'
    assert c.post('/api/online/experiment',json={'opponent':'Balanced','games':4,'seed':2026}).status_code==400
    gate=a.extensions['online_compute'];gate.acquire()
    try:
        assert c.get(u).status_code==503
        assert c.get('/api/health').status_code==200
    finally:gate.release()
    # Isolated quota is independent of another browser. Eviction affects only owner's own oldest.
    small=create_app(clock=clk,capacity=2,ttl=10);x,y,z=[small.test_client() for _ in range(3)]
    p=x.post('/api/match',json={}).json;q=y.post('/api/match',json={}).json
    assert z.post('/api/match',json={}).status_code==503
    assert x.get('/api/match/'+p['session']).status_code==200
    assert y.get('/api/match/'+q['session']).status_code==200
    clk.add(11);assert x.get('/api/match/'+p['session']).status_code==404
    assert z.post('/api/match',json={}).status_code==201
    tiny=create_app(clock=clk,max_shots=1);t=tiny.test_client();state=t.post('/api/match',json={}).json
    r=post(t,state,clk,'step');assert r.json['invalid_reason']=='online_shot_limit' and r.json['game_over']
    assert r.json['archive'] is None and t.get('/api/match/'+state['session']+'/export').json['score_final'] is None
    # Rate limiting after burst and no mutation on rejection.
    rate=create_app(clock=clk);v=rate.test_client();srate=v.post('/api/match',json={}).json
    for _ in range(12):
        action='step' if srate['pending'] else 'next'
        r=v.post('/api/match/'+srate['session'],json={'revision':srate['revision'],'action':action})
        assert r.status_code==200,r.json;srate=r.json
    r=v.post('/api/match/'+srate['session'],json={'revision':srate['revision'],'action':'step' if srate['pending'] else 'next'})
    assert r.status_code==429 and v.get('/api/match/'+srate['session']).json['revision']==srate['revision']
    # Follow actual scoring rule for all 4 hitter/winner combinations; both sides at deuce.
    for hitter in (1,2):
        for winner in (1,2):
            for score in ([0,0],[20,20],[29,29]):
                d=award(score,winner,hitter)
                assert d['score_after'][winner-1]==score[winner-1]+1 and d['score_after'][2-winner]==score[2-winner]
                assert d['next_server']==winner
    summary={'status':'PASS','python':__import__('sys').version.split()[0],'numpy':np.__version__,'kernel_sha256':s['kernel_sha256'],
             'seed':2027,'score':trace['score_final'],'shots':trace['total_shots'],'searches':trace['searches'],
             'observations':trace['observations'],'rollouts':trace['total_rollouts'],'full_matches':2,
             'chunks':len(times)+len(tb),'chunk_ms_median':float(np.median(times+tb)),'chunk_ms_p95':float(np.percentile(times+tb,95)),
             'mini_attempted':mini.json['summary']['attempted'],'mini_elapsed_seconds':mini.json['elapsed_seconds'],
             'notes':'Flask test client, local execution; no network or GPU timing. Two equal-seed traces matched ignoring timing and archive metadata.'}
    print(json.dumps(summary,ensure_ascii=False,indent=2))
if __name__=='__main__':run()
