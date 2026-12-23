"""4D end-to-end acceptance: actual saved reference rows vs live API, exact events and evidence."""
from pathlib import Path
import tempfile,json,time
import numpy as np
from decision_engine import Engine, LABELS, CANDIDATES, STYLES
from lab_server import create_app
from test_live import valid_event
ROOT=Path(__file__).resolve().parent
def main():
    e=Engine();report=[];trace=None
    with tempfile.TemporaryDirectory() as d:
        base=Path(d);app=create_app(e,job_dir=base/'lab',sens_dir=base/'sens',archive_dir=base/'archive');c=app.test_client()
        cfg=dict(source='reference',opponent='Balanced',policy='Adaptive',mode='replay',seed=2027,acknowledge=True)
        for change in [dict(source='missing'),dict(policy='fake'),dict(opponent='fake'),dict(seed=999),dict(acknowledge=False),dict(mode='independent')]:
            assert c.post('/api/advisor/deploy',json=cfg|change).status_code in (400,404)
        for opp in STYLES:
            for policy,seed in [('Adaptive',2027),('Attack',2026)]:
                r=c.post('/api/advisor/deploy',json=cfg|dict(opponent=opp,policy=policy,seed=seed))
                assert r.status_code==201,r.data
                dpl=r.json['deployment'];sid=r.json['session'];url='/api/match/'+sid
                s=c.get(url).json
                assert s['revision']==0 and s['rally']['server']==dpl['initial_server'] and s['kernel_sha256']==e.digest
                bad=c.post(url,json=dict(action='step',revision=0,config=dict(budget=128)))
                assert bad.status_code==400 and c.get(url).json['revision']==0
                checks=0;ms=[];search_times=[];predictions=0;top1=0
                while not s['game_over']:
                    prev=s
                    r=c.post(url,json=dict(revision=s['revision'],action='step' if s['pending'] else 'next',config=s['config']))
                    assert r.status_code==200,r.data;s=r.json
                    if not prev['pending']:continue
                    ev=s['rally']['strokes'][-1];idx=valid_event(e,ev)
                    assert s['revision']==prev['revision']+1 and ev['state']==prev['pending']['state']
                    assert ev['type']==prev['pending']['type']
                    ms.append(ev['telemetry']['compute_ms'])
                    if 'opponent_prediction' in ev:
                        predictions+=1;top1+=int(max(ev['opponent_prediction'],key=ev['opponent_prediction'].get)==ev['sampled_next_type'])
                    if 'observed_opponent' in ev:
                        x=ev['observed_opponent'];before=s['rally']['strokes'][-2]
                        assert x['prediction']==before['opponent_prediction'] and x['actual']==ev['type']==before['sampled_next_type']
                        assert x['probability']==x['prediction'][x['actual']]
                    if 'decision' in ev:
                        x=ev['decision'];p=ev['decision_evidence'];assert p['method']=='same_live_rollouts'
                        search_times.append(x['planning_ms'])
                        assert sum(a['attempted'] for a in p['actions'])==x['rollouts']
                        assert sum(a['attempted']-a['resolved'] for a in p['actions'])==x['capped_rollouts']
                        assert all(x['action_samples'][a['technique']]['wins']==a['wins'] for a in p['actions'])
                        vals=[x['action_values'].get(k,0) for k in LABELS]
                        for j,z in enumerate(CANDIDATES):
                            assert abs(e.candidate[j,idx]@vals-x['candidate_win_probability'][z])<1e-12
                        assert abs(sum(a['executed_probability']*a['estimate'] for a in p['actions'])-x['candidate_win_probability'][x['selected_strategy']])<1e-12
                        for row in p['candidates']:
                            assert row['score']==x['candidate_win_probability'][row['strategy']]
                            assert row['interval'][0]-1e-10<=row['score']<=row['interval'][1]+1e-10
                        checks+=1
                    else:assert 'decision_evidence' not in ev
                assert s['replay_audit']['status']=='matched',s['replay_audit']
                assert all(s['replay_audit']['checks'].values()) and s['archive'] and not s['archive_error']
                exp=c.get(url+'/export').json;archive=json.loads((base/'archive'/s['archive']).read_text())
                assert exp==archive and exp['score_final']==s['score'] and len(exp['rallies'])==sum(s['score'])
                if policy=='Attack':assert not checks and s['total_rollouts']==0
                else:assert checks==s['searches'] and checks>0
                assert c.post(url,json=dict(revision=0,action='step')).status_code==409
                row=dict(opponent=opp,policy=policy,seed=seed,initial_server=s['initial_server'],score=s['score'],
                    expected_score=[dpl['expected']['p1'],dpl['expected']['p2']],strokes=s['total_shots'],searches=s['searches'],rollouts=s['total_rollouts'],
                    checks=checks,step_ms_median=float(np.median(ms)),step_ms_p95=float(np.percentile(ms,95)),
                    search_ms_median=float(np.median(search_times)) if search_times else None,
                    predictions=predictions,top1_sampled=top1,parity=s['replay_audit']['checks'])
                report.append(row);print(row,flush=True)
                if opp=='Balanced' and policy=='Adaptive':trace=exp
        # New-seed independent mode locks actual evidence but has no expected result.
        r=c.post('/api/advisor/deploy',json=cfg|dict(mode='independent',seed=46001))
        assert r.status_code==201 and r.json['deployment']['expected'] is None
        x=c.get('/api/match/'+r.json['session']).json
        assert x['seed']==46001 and x['initial_server']==1 and x['deployment']['mode']=='independent'
        # Verify completed files available after session registry is restarted.
        c2=create_app(e,job_dir=base/'lab',sens_dir=base/'sens',archive_dir=base/'archive').test_client()
        assert c2.get(url+'/export').json==archive
    # Force a one-stroke cap for a test only: no phantom point or valid final score.
    import live_engine as le
    from unittest.mock import patch
    with patch.object(le,'CAP',1):
        m=le.LiveMatch(e,2027,{},2);state=m.advance({})
        assert state['invalid_reason']=='rally_cap' and state['game_over'] and state['score']==[0,0]
        assert m.export()['score_final'] is None and len(m.export()['rallies'])==1
    with patch.object(le,'local_plan',side_effect=RuntimeError('unresolved planning state')):
        m=le.LiveMatch(e,2027,{},2);state=m.advance({})
        assert state['invalid_reason']=='unresolved_planning' and state['game_over'] and state['score']==[0,0]
    out=ROOT/'results_v2_integrated';out.mkdir(exist_ok=True)
    (out/'validation.json').write_text(json.dumps(dict(status='PASS',kernel_sha256=e.digest,games=report),indent=2,ensure_ascii=False),encoding='utf-8')
    (out/'example_deployed_trace.json').write_text(json.dumps(trace,indent=2,ensure_ascii=False),encoding='utf-8')
    print('PASS: six reference games, same-seed exact replay, actual evidence, frozen config, archive and independent deployment.',flush=True)
if __name__=='__main__':main()
