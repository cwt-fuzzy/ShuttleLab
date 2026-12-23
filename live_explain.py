"""Explain the ACTUAL local-plan draw; never call RNG, search or choose again."""
import math
from collections import Counter
from statistics import NormalDist
import numpy as np
from decision_engine import LABELS, STYLES, CANDIDATES, ANCHOR
def explain_draw(e,idx,dec,q):
    acts=dec['action_samples'];crit=NormalDist().inv_cdf(1-.05/(2*len(acts)))
    lo=np.zeros(len(LABELS));hi=lo.copy()
    actions=[]
    for z,a in acts.items():
        j=LABELS.index(z);n=a['resolved'];p=a['wins']/n
        den=1+crit**2/n;mid=(p+crit**2/(2*n))/den
        rad=crit*math.sqrt(p*(1-p)/n+crit**2/(4*n*n))/den
        lo[j]=max(0.,mid-rad);hi[j]=min(1.,mid+rad)
        actions.append(dict(technique=z,**a,estimate=p,interval=[float(lo[j]),float(hi[j])],executed_probability=float(q[j])))
    weights=e.candidate[:,idx];c=CANDIDATES.index(dec['selected_strategy']);anchor=STYLES.index(ANCHOR)
    scores=dec['candidate_win_probability'];candidates=[]
    for j,z in enumerate(CANDIDATES):
        w=weights[j];diff=weights[c]-w
        candidates.append(dict(strategy=z,score=scores[z],interval=[float(w@lo),float(w@hi)],
          gap=scores[CANDIDATES[c]]-scores[z],gap_interval=[float(np.maximum(diff,0)@lo+np.minimum(diff,0)@hi),
          float(np.maximum(diff,0)@hi+np.minimum(diff,0)@lo)]))
    candidates.sort(key=lambda x:-x['score'])
    a=next(x for x in candidates if x['strategy']==ANCHOR)
    return dict(method='same_live_rollouts',conditional=True,actions=actions,candidates=candidates,
        gain=a['gap'],gain_interval=a['gap_interval'],
        supported_advantage=all(x['gap_interval'][0]>0 for x in candidates if x['strategy']!=dec['selected_strategy']),
        note='Conditional rally estimates under fixed Attack continuation; approximate simultaneous action-level Wilson intervals propagated to candidate scores. Not model uncertainty.')

def replay_audit(m):
    d=m.deployment
    if not d or not d['expected']:return None
    if not m.game_over:return {'status':'pending'}
    actual=dict(p1=m.score[0],p2=m.score[1],rallies=len(m.rallies),strokes=m.total_shots,
        lengths=[len(r['strokes']) for r in m.rallies],searches=m.searches,rollouts=m.total_rollouts,
        decisions=dict(Counter(s['decision']['selected_strategy'] for r in m.rallies for s in r['strokes'] if 'decision' in s)))
    return dict(status='matched' if actual==d['expected'] else 'mismatch', checks={k:actual[k]==v for k,v in d['expected'].items()}, actual=actual)
