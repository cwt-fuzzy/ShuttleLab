"""4A API, seeded parity, scoring, statistics, persistence and cancellation."""
import csv, io, json, tempfile, time
from pathlib import Path
from decision_engine import Engine,STYLES
from live_engine import LiveMatch
from lab_server import create_app
from lab_engine import one_game,validate_config,summarize,wilson,matched,OUT
from lab_jobs import JobManager

def main():
    e=Engine()
    for opp in STYLES:
        for policy in ['Markov','Adaptive']:
            config=dict(opponent=opp,policy=policy,budget=128)
            m=LiveMatch(e,2026,config)
            while not m.game_over:
                m.advance({})
                if m.pending is None and not m.game_over:m.next_rally()
            r=one_game(e,opp,policy,128,2026,0)
            assert r['valid'] and [r['p1'],r['p2']]==m.score
            assert r['lengths']==[len(x['strokes']) for x in m.rallies]
            assert r['strokes']==m.total_shots and r['searches']==m.searches and r['rollouts']==m.total_rollouts
            other=one_game(e,opp,policy,128,2026,0)
            assert {k:v for k,v in r.items() if not k.endswith('_ms')}=={k:v for k,v in other.items() if not k.endswith('_ms')}
    assert wilson(0,0)==[None,None] and wilson(0,10)[0]==0 and abs(wilson(10,10)[1]-1)<1e-12
    assert matched([dict(seed=1,p1_win=1,valid=True)], [dict(seed=1,p1_win=0,valid=True)])==dict(n=1,delta=1.,ci=[None,None])
    ref=json.loads((OUT/'reference.json').read_text(encoding='utf-8'))
    s=summarize(ref['games'],ref['config'])
    assert s==ref['summary'] and ref['kernel_sha256']==e.digest
    assert s['valid']==1500 and s['invalid']==0
    for row in ref['games']:
        p1,p2=row['p1'],row['p2'];assert (max(p1,p2)>=21 and abs(p1-p2)>=2) or max(p1,p2)==30
        assert sum(row['lengths'])==row['strokes'] and p1+p2==row['rallies']
    for g in s['groups']:assert sum(g['histogram'])==g['points'] and g['n']==100
    with tempfile.TemporaryDirectory() as d:
        app=create_app(e,job_dir=d);c=app.test_client()
        assert c.get('/').status_code==200 and c.get('/lab').status_code==200 and c.get('/lab/app.js').status_code==200
        assert c.get('/api/lab/config').json['kernel_sha256']==e.digest
        assert c.get('/api/lab/reference').json['summary']==s
        for config in [dict(games=0),dict(opponents=[]),dict(policies=['fake']),dict(budget=129),dict(seed=2**32),dict(extra=1)]:
            assert c.post('/api/lab/jobs',json=config).status_code==400
        cfg=dict(games=2,opponents=['Balanced'],policies=['Markov','Adaptive'],budget=128)
        start=c.post('/api/lab/jobs',json=cfg);assert start.status_code==202
        jid=start.json['id'];url='/api/lab/jobs/'+jid
        end=time.monotonic()+40;seq=[]
        while time.monotonic()<end:
            v=c.get(url).json;seq.append(v['done'])
            if v['status'] in ('completed','failed','cancelled'):break
            time.sleep(.025)
        assert v['status']=='completed' and v['done']==4 and v['summary']['valid']==4 and seq==sorted(seq)
        r=c.get('/api/lab/export/'+jid+'/csv');assert r.status_code==200 and len(list(csv.DictReader(io.StringIO(r.data.decode('utf-8-sig')))))==4
        assert len(c.get('/api/lab/export/'+jid+'/json').json['games'])==4
        cfg.update(games=100,budget=2048)
        jid2=c.post('/api/lab/jobs',json=cfg).json['id']
        assert c.post('/api/lab/jobs',json=cfg).status_code==409
        assert c.post('/api/lab/jobs/'+jid2+'/cancel').status_code==200
        end=time.monotonic()+20
        while time.monotonic()<end:
            v=c.get('/api/lab/jobs/'+jid2).json
            if v['status'] not in ('running','queued','cancelling'):break
            time.sleep(.025)
        assert v['status']=='cancelled' and v['done']<v['total']
        restored=JobManager(e,d)
        assert restored.list_state()['latest']==jid2 and restored.snapshot(jid)['done']==4
        assert restored.snapshot(jid2)['status']=='cancelled'
        assert restored.result(jid)['config']['service']=='Alternate'
    print('PASS: 6 full-game parity + reproducibility; 1500 verified reference games; Flask, progress, cancellation, persisted results, exports.')
if __name__=='__main__':main()
