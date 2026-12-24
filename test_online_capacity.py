"""Bounded-store capacity and multiple complete games; sequential round robin, not public throughput certification."""
import json,time,resource
import numpy as np
from online_server import create_app,MAX_MATCHES,CHUNK
from score_rules import award,game_over
from test_online import Clock
def run():
    clock=Clock();app=create_app(clock=clock);clients=[app.test_client() for _ in range(MAX_MATCHES)]
    states=[];cfgs=[];latencies=[];start=time.perf_counter()
    for i,c in enumerate(clients):
        cfg=dict(opponent=('Balanced','Attack','Control')[i%3],policy='Adaptive',budget=512 if i==0 else 128)
        cfgs.append(cfg)
        r=c.post('/api/match',json=dict(seed=2026+i,config=cfg,opponent_model='infer',initial_server=1+i%2))
        assert r.status_code==201;states.append(r.json)
    assert app.test_client().post('/api/match',json={}).status_code==503
    while any(not s['game_over'] for s in states):
        for i,(c,s,cfg) in enumerate(zip(clients,states,cfgs)):
            if s['game_over']:continue
            clock.add(.2);t=time.perf_counter()
            r=c.post('/api/match/'+s['session'],json=dict(action='finish',revision=s['revision'],config=cfg))
            latencies.append((time.perf_counter()-t)*1000)
            assert r.status_code==200,r.json;assert 1<=r.json['revision']-s['revision']<=CHUNK
            states[i]=r.json
    games=[];combos={}
    for i,(c,s) in enumerate(zip(clients,states)):
        assert not s['invalid_reason'],s
        t=c.get('/api/match/'+s['session']+'/export').json
        score=[0,0]
        for row in t['rallies']:
            w=row['winner'];h=row['strokes'][-1]['hitter'];p=award(score,w,h)
            assert row['point_award']==p
            score=p['score_after'];key=f'H{h}_W{w}';combos[key]=combos.get(key,0)+1
        assert game_over(score) and score==t['score_final']
        assert clients[(i+1)%len(clients)].get('/api/match/'+s['session']).status_code==404
        games.append(dict(seed=t['seed'],budget=cfgs[i]['budget'],score=score,points=sum(score),shots=t['total_shots'],searches=t['searches'],rollouts=t['total_rollouts']))
    print(json.dumps({'status':'PASS','retained_games':len(games),'ninth_client_rejected':True,'games':games,
        'score_combinations':combos,'total_points':sum(g['points'] for g in games),'total_shots':sum(g['shots'] for g in games),
        'total_searches':sum(g['searches'] for g in games),'chunk_ms_p95':float(np.percentile(latencies,95)),
        'process_peak_rss_mib_linux':resource.getrusage(resource.RUSAGE_SELF).ru_maxrss/1024,
        'wall_seconds':time.perf_counter()-start,'note':'Round-robin local Flask test client, 8 retained full games; RSS includes test process and reference data. Not simultaneous CPU throughput or Render memory.'},indent=2))
if __name__=='__main__':run()
