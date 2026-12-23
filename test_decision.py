# -*- coding: utf-8 -*-
"""Deterministic structural and statistical smoke tests. No additional packages required beyond numpy."""
from decision_engine import *

def test():
    e=Engine()
    assert len(e.states)>0 and len(e.cont_ids)>0
    rng=np.random.default_rng(9942)
    for opp in STYLES:
        p=e.planning(opp,128,4109);p2=e.planning(opp,128,4109)
        assert np.array_equal(p['choice'],p2['choice'])
        assert np.array_equal(p['scores'],p2['scores'])
        base=e.policy('Balanced',opp)
        assert np.allclose(e.exact(base)[e.starts].mean(),.5,atol=1e-9) if opp=='Balanced' else True
        for name in POLICIES:
            q=e.policy(name,opp,p['choice'])
            assert np.array_equal(q[e.p2_ids],base[e.p2_ids]) # same opponent for every tested strategy
            assert np.allclose(q[e.events[:,0]>0].sum(1),1)
            assert np.all(q[e.markov==0]==0)
            w,l,stats,caps=e.resolved_trials(np.tile(e.starts,2000),q,rng,True)
            assert np.all(w>=0) and stats['shots'].sum()==l.sum()-len(l)
            assert abs((w==0).mean()-e.exact(q)[e.starts].mean())<.05
        game=e.trace_game(opp,'Adaptive',8120,p)
        previous=[0,0]
        for n,r in enumerate(game['rallies']):
            assert r['score_before']==previous
            assert r['server']==(game['rallies'][n-1]['winner'] if n else 1)
            assert r['strokes'][0]['type']=='SERVE'
            events=r['strokes']
            for i,ev in enumerate(events):
                assert ev['stroke']==i+1
                assert ev['hitter']==(r['server'] if i%2==0 else 3-r['server'])
                if i<len(events)-1:
                    assert ev['outcome']=='continue' and ev['sampled_next_type']==events[i+1]['type']
                    assert ev['executed_next_distribution'][ev['sampled_next_type']]>0
                    assert abs(sum(ev['executed_next_distribution'].values())-1)<1e-10
                    if 'decision' in ev:
                        d=ev['decision'];assert ev['hitter']==2
                        assert abs(d['candidate_win_probability'][d['selected_strategy']]-max(d['candidate_win_probability'].values()))<1e-10
                    if ev['hitter']==1:assert 'opponent_prediction' in ev
                else:assert ev['outcome']=='P'+str(r['winner'])
            previous=previous.copy();previous[r['winner']-1]+=1
            assert previous==r['score_after']
        assert previous==game['score_final']
        assert (max(previous)>=21 and abs(previous[0]-previous[1])>=2) or max(previous)==30
        assert max(previous)<=30
    print('PASS: probability normalization, empirical support, reproducibility, same opponent, Bellman cross-check, shot alternation, scoring and 3D trace consistency')
if __name__=='__main__':test()
