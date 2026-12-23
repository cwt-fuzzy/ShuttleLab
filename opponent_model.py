"""Online style inference without seeing the scenario label.
The actual simulated opponent still samples from the selected true style.
The AI uses only observed, committed P2 replies and the model's conditional likelihood.
"""
import numpy as np
from decision_engine import LABELS, STYLES, ANCHOR

DRIFT=.06
MODES=('known','infer')

def initial():
    return np.full(len(STYLES),1/len(STYLES))

def observe(e,belief,previous,action):
    # A small random-switch prior lets the posterior recover after a style change.
    likelihood=e.style[:,previous,LABELS.index(action)]
    prior=(1-DRIFT)*np.asarray(belief)+DRIFT/len(STYLES)
    weight=prior*likelihood
    if not np.isfinite(weight).all() or weight.sum()<=0:
        raise ValueError('observed reply is unsupported')
    return weight/weight.sum()

def forecast(e,idx,belief):
    return np.asarray(belief)@e.style[:,idx,:]

def continuation(e,belief):
    q=e.policy(ANCHOR,'Balanced')
    q[e.p2_ids]=np.einsum('s,sij->ij',np.asarray(belief),e.style[:,e.p2_ids,:])
    return q

def to_dict(b):
    return dict(zip(STYLES,map(float,b)))
