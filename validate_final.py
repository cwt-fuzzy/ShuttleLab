"""4E-4 reproducible acceptance suite, no synthetic performance values.
Run: python validate_final.py [--output path].
"""
import argparse, json, platform, time, hashlib, sys
from pathlib import Path
from collections import Counter
from copy import deepcopy
from tempfile import TemporaryDirectory
import numpy as np
from decision_engine import Engine, STYLES, LABELS, CANDIDATES, ANCHOR, CAP, key_of
from live_engine import LiveMatch, local_plan
from lab_engine import one_game
from live_server import create_app
from postmatch import analyse
from score_rules import award, game_over
from opponent_model import initial, observe, forecast, continuation

ROOT=Path(__file__).resolve().parent
def semantic(x):
    if isinstance(x,dict):return {k:semantic(v) for k,v in x.items() if not k.endswith('_ms')}
    if isinstance(x,list):return [semantic(v) for v in x]
    return x
def digest(x):
    return hashlib.sha256(json.dumps(semantic(x),sort_keys=True,separators=(',',':'),ensure_ascii=False).encode()).hexdigest()
def stats(v):
    return dict(n=len(v),median_ms=float(np.median(v)),p95_ms=float(np.percentile(v,95)),max_ms=float(max(v))) if v else dict(n=0)
def play(e,seed,opp,budget,mode,server,policy='Adaptive',switch=False):
    m=LiveMatch(e,seed,dict(opponent=opp,budget=budget,policy=policy),initial_server=server,opponent_model=mode)
    wall=time.perf_counter();steps=[];search=[];comb=Counter();switch_at=None
    while not m.game_over:
        if m.pending is None:
            wanted=m.rallies[-1]['winner'];m.next_rally()
            assert m.rally['server']==wanted and m.rally['score_before']==m.score and m.pending['hitter']==wanted
        q={'opponent':'Control' if switch and len(m.rallies)>=12 else opp}
        if q['opponent']!=opp and switch_at is None:switch_at=m.observations
        before=m.score.copy()
        t=time.perf_counter();s=m.advance(q);steps.append((time.perf_counter()-t)*1000)
        ev=s['rally']['strokes'][-1]
        if 'decision' in ev:search.append(ev['decision']['planning_ms'])
        if ev['outcome'] in ('P1','P2'):
            winner=int(ev['outcome'][1]);p=award(before,winner,ev['hitter'])
            assert p==ev['point_award']==s['rally']['point_award'] and p['score_after']==s['score'] and s['rally']['winner']==winner
            comb[f'H{ev["hitter"]}_W{winner}']+=1
        else:assert before==s['score']
    trace=m.export()
    assert not m.invalid_reason and game_over(m.score) and sum(m.score)==len(trace['rallies'])
    a=analyse(e,trace)
    assert a['score']==m.score and a['searches']==m.searches and a['rolls']==m.total_rollouts
    return trace,a,dict(style=opp,mode=mode,policy=policy,budget=budget,seed=seed,first=server,score=m.score,points=len(m.rallies),strokes=m.total_shots,searches=m.searches,rollouts=m.total_rollouts,combinations=dict(comb),step=stats(steps),search=stats(search),seconds=time.perf_counter()-wall,observations=a['observations'],regret_pp=None if a['regret'] is None else 100*a['regret'],forecast_brier=a['prediction'][2]['brier'],hybrid_brier=a['prediction'][1]['brier'],switch_observation=switch_at,trace_sha256=digest(trace))

def main(out):
    e=Engine();begin=time.perf_counter();checks=[];games=[];example=None;switched=None;fixtures=[]
    for a in range(30):
      for b in range(30):
        expected=max(a,b)>=21 and abs(a-b)>=2
        assert game_over([a,b])==expected
        if expected:continue
        for win in (1,2):
          for hit in (1,2):
            p=award([a,b],win,hit)
            assert p['score_after'][win-1]==[a,b][win-1]+1 and p['score_after'][2-win]==[a,b][2-win]
            assert p['next_server']==win and (p['visual']=='in')==(win==hit)
    for p in [[20,20],[21,20],[29,29],[28,29],[29,28]]:
        for win in (1,2):
            pts=award(p,win,3-win);assert pts['game_over']==game_over(pts['score_after'])
    assert not game_over([21,20]) and game_over([22,20]) and game_over([30,29]) and game_over([29,30])
    checks.append('21分、两分领先、30分封顶；全比分状态与两方加分映射')
    # Every transition is independently checked against the raw relative terminal counts.
    for i,state in enumerate(e.states):
        counts,t,_=e.distribution(state);h=state[3]
        expected=np.array([counts.sum(),t[h],t[1-h]],float);expected/=expected.sum()
        assert np.allclose(expected,e.events[i])
    e.check();checks.append('全部可达状态概率守恒、动作支持集、HIT_WIN/RECV_WIN 身份映射')
    # Hidden-style issue: same observed history, same model prediction/search regardless of actual setting.
    idx=int(e.p2_ids[len(e.p2_ids)//2]);belief=initial()
    assert np.allclose(forecast(e,idx,belief),e.style[:,idx,:].mean(0))
    k=LABELS[int(np.argmax(e.style[1,idx]))];b=observe(e,belief,idx,k)
    assert abs(b.sum()-1)<1e-12
    ix=int(e.cont_ids[len(e.cont_ids)//2])
    x,q=local_plan(e,ix,'Attack',128,np.random.default_rng(18),True,b)
    y,r=local_plan(e,ix,'Control',128,np.random.default_rng(18),True,b)
    assert semantic(x)==semantic(y) and np.array_equal(q,r)
    checks.append('同一已观测历史、同种子下搜索不读取真实场景风格标签')
    # Known-mode parity across all three styles, both services and all budgets.
    for m in ['known','infer']:
      for i,opp in enumerate(STYLES):
        for budget in (128,512,2048):
          seed=2026+i;server=1+(i%2)
          t,a,row=play(e,seed,opp,budget,m,server)
          if m=='known':
            batch=one_game(e,opp,'Adaptive',budget,seed,server-1)
            assert [batch['p1'],batch['p2']]==row['score'] and batch['strokes']==row['strokes'] and batch['searches']==row['searches'] and batch['rollouts']==row['rollouts']
          elif budget==512 and opp=='Attack':example=t
          games.append(row);fixtures.extend(t['rallies'])
          print(m,opp,budget,row['score'],round(row['step']['p95_ms'],3),flush=True)
    checks.append('9组已知风格实时/批量同种子完整对局一致')
    # Intentional attack->control intervention for unknown style, reproduce entire trajectory.
    for seed in (2040,2041,2042):
      t,a,row=play(e,seed,'Attack',128,'infer',1+seed%2,switch=True)
      t2,_,_=play(e,seed,'Attack',128,'infer',1+seed%2,switch=True)
      assert digest(t)==digest(t2)
      assert row['switch_observation'] is not None and len(a['configs'])==2
      games.append(row);fixtures.extend(t['rallies'])
      if switched is None:switched=t
    checks.append('3组风格中途切换，逐拍概率、选择、样本、比分与轨迹哈希可复现')
    # Fixed modes and score assertions across 12 games each policy.
    for policy in ['Markov','Attack','Balanced','Control']:
      for i in range(6):
        t,a,row=play(e,3050+i,STYLES[i%3],128,'infer',1+i%2,policy)
        assert not row['searches']
        games.append(row);fixtures.extend(t['rallies'])
    checks.append('24场固定策略完整对局计分复核，无伪造动态搜索')
    with TemporaryDirectory() as d:
        c=create_app(e,archive_dir=Path(d)).test_client()
        http=[]
        for seed,first in [(901,1),(902,2)]:
            s=c.post('/api/match',json=dict(seed=seed,opponent_model='infer',initial_server=first,config=dict(budget=128))).json;url='/api/match/'+s['session']
            for _ in range(40):
                if s['game_over']:break
                action='step' if s['pending'] else 'next'
                t=time.perf_counter();resp=c.post(url,json=dict(action=action,revision=s['revision'],config={}))
                http.append((time.perf_counter()-t)*1000);assert resp.status_code==200
                s=resp.json
                assert c.post(url,json=dict(action='step',revision=s['revision']-1,config={})).status_code==409
            if not s['game_over']:s=c.post(url,json=dict(action='finish',revision=s['revision'],config={})).json
            t=c.get(url+'/export').json;assert analyse(e,t)['score']==s['score']
        checks.append('API会话隔离、旧修订重复请求拒绝、快速完赛与归档')
    for what in ['award','posterior','score']:
        bad=deepcopy(example)
        if what=='award':bad['rallies'][0]['point_award']['winner']=3-bad['rallies'][0]['winner']
        if what=='posterior':bad['rallies'][0]['strokes'][0]['style_belief']['Attack']=.9
        if what=='score':bad['rallies'][0]['score_after'][0]+=1
        try:analyse(e,bad)
        except ValueError:pass
        else:raise AssertionError(what)
    checks.append('损坏的终止凭证、比分与后验拒绝导入')
    combinations=Counter()
    for r in games:combinations.update(r['combinations'])
    assert len(combinations)==4 and all(combinations.values())
    report=dict(status='PASS',kernel_sha256=e.digest,environment=dict(python=sys.version.split()[0],numpy=np.__version__,platform=platform.platform(),processor=platform.processor()),states=e.ns,checks=checks,games=games,total_games=len(games),points=sum(x['points'] for x in games),strokes=sum(x['strokes'] for x in games),searches=sum(x['searches'] for x in games),rollouts=sum(x['rollouts'] for x in games),combinations=dict(combinations),api_latency=stats(http),seconds=time.perf_counter()-begin,
        note='Measured in this execution environment; HTTP measurements use Flask test client, excluding network and GPU. Model-only results.')
    out.mkdir(exist_ok=True,parents=True)
    for n,v in [('validation.json',report),('online_example.json',example),('switch_example.json',switched)]:
        (out/n).write_text(json.dumps(v,ensure_ascii=False,indent=2,allow_nan=False),encoding='utf8')
    (out/'score_fixtures.json').write_text(json.dumps([dict(server=r['server'],winner=r['winner'],score_before=r['score_before'],score_after=r['score_after'],point_award=r['point_award'],strokes=[dict(hitter=r['strokes'][-1]['hitter'],outcome=r['strokes'][-1]['outcome'])]) for r in fixtures]),encoding='utf8')
    print('PASS',report['total_games'],report['points'],report['strokes'],report['combinations'],flush=True)
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--output',type=Path,default=ROOT/'results_v2_final');main(p.parse_args().output)
