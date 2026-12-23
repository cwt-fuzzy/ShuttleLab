"""4E acceptance checks in temporary folders."""
import tempfile, json
from pathlib import Path
from copy import deepcopy
from decision_engine import Engine
from lab_server import create_app
from live_engine import LiveMatch
from postmatch import analyse

def comparable(t):
    return [[(s['state'],s['type'],s.get('sampled_next_type'),s.get('executed_next_distribution'),s.get('decision',{}).get('selected_strategy'),s.get('decision',{}).get('action_samples'),s['outcome']) for s in r['strokes']] for r in t['rallies']]

def run():
    e=Engine()
    with tempfile.TemporaryDirectory() as d:
        base=Path(d);app=create_app(e,job_dir=base/'jobs',sens_dir=base/'sens',archive_dir=base/'archive');c=app.test_client()
        ex=c.get('/api/review/example').json
        assert ex['score']==[21,10] and ex['shots']==336 and ex['searches']==151 and ex['rolls']==327168
        assert sum(r['length'] for r in ex['rows'])==ex['shots']
        assert sum(v['ai'] for v in ex['responses'])==ex['searches']
        assert sum(sum(row) for row in ex['confusion'])==ex['prediction'][2]['n']
        for url in ['/home','/review/example','/review/example?download','/api/review/example/animation','/report/experiment/reference?download']:
            assert c.get(url).status_code==200
        t=json.loads(c.get('/api/review/example/trace').data)
        for change in ['incomplete','fingerprint','score','prediction','decision']:
            bad=deepcopy(t)
            if change=='incomplete':bad['game_over']=False
            elif change=='fingerprint':bad['kernel_sha256']='wrong'
            elif change=='score':bad['rallies'][0]['score_after']=[5,1]
            elif change=='prediction':bad['rallies'][0]['strokes'][0]['markov_next']={k:1/6 for k in ex['labels']}
            elif change=='decision':next(s for r in bad['rallies'] for s in r['strokes'] if 'decision' in s)['decision']['rollouts']+=1
            assert c.post('/api/review/import',json=bad).status_code==400,change
        v=c.post('/api/review/import',json=t);assert v.status_code==200,v.json
        assert c.get('/api/review/'+v.json['id']).json['score']==ex['score']
        for policy in ['Attack','Adaptive']:
            cfg=dict(opponent='Balanced',policy=policy,budget=128)
            seed=2027
            s=c.post('/api/match',json=dict(seed=seed,config=cfg)).json;sid=s['session'];u='/api/match/'+sid
            s=c.post(u,json=dict(action='step',revision=s['revision'],config=cfg)).json
            assert c.post(u,json=dict(action='finish',revision=0,config=cfg)).status_code==409
            s=c.post(u,json=dict(action='finish',revision=s['revision'],config=cfg)).json
            assert s['game_over'] and not s['invalid_reason'],s
            direct=LiveMatch(e,seed,cfg)
            while not direct.game_over:
                if direct.pending is None:direct.next_rally()
                direct.advance(cfg)
            trace=json.loads(c.get(u+'/export').data)
            assert comparable(trace)==comparable(direct.export())
            a=c.get('/api/review/'+sid).json
            assert a['score']==trace['score'] and (a['searches']>0)==(policy=='Adaptive')
            if policy=='Attack':assert a['gain'] is None and a['regret'] is None
            assert c.get('/review/'+sid+'?download').status_code==200
        direct=LiveMatch(e,2028,dict(opponent='Balanced',policy='Attack',budget=128))
        while not direct.game_over:
            if direct.pending is None:direct.next_rally()
            direct.advance(dict(opponent='Control' if sum(direct.score)>8 else 'Balanced',policy='Adaptive' if sum(direct.score)>13 else 'Attack',budget=128))
        a=analyse(e,direct.export());assert len(a['configs'])>=2 and a['searches']>0
    print('PASS: 4E example, endpoint/report downloads, tampered record rejection, import, fixed and adaptive, fast-finish parity and mixed configurations.')
if __name__=='__main__':run()
