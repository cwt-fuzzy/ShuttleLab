"""Stage 3D: stateful, one-stroke-at-a-time tactical simulation.
The empirical transition kernel, Random Forest probability tables, terminal events,
tactical weights and score rules are inherited from Stage 3A.
"""
from dataclasses import dataclass
from collections import Counter
from copy import deepcopy
from pathlib import Path
import time
import numpy as np
from live_explain import explain_draw, replay_audit
from score_rules import award, game_over as score_over
from opponent_model import MODES, initial, observe, forecast, continuation, to_dict
from decision_engine import Engine, LABELS, STYLES, CANDIDATES, POLICIES, ANCHOR, CAP, key_of

BUDGETS = (128, 512, 2048)
DEFAULT = dict(opponent='Balanced', policy='Adaptive', budget=512)
SCHEMA = 'shuttlelab-live-v1'

def config_of(raw, prior=None):
    if not isinstance(raw, dict):
        raise ValueError('config must be an object')
    if set(raw)-set(DEFAULT):
        raise ValueError('unknown configuration field')
    c = {**(prior or DEFAULT), **raw}
    if c['opponent'] not in STYLES or c['policy'] not in POLICIES or type(c['budget']) is not int or c['budget'] not in BUDGETS:
        raise ValueError('invalid opponent, policy or rollout budget')
    return c

def prob_dict(probs):
    return dict(zip(LABELS, map(float, probs)))

def local_plan(engine, idx, opp, budget, rng, detail=False, belief=None):
    """Current state only. Same stratified MC evaluation as Engine.planning.
    Evaluate each distinct supported post-response state with independent rollouts,
    using the frozen Anchor continuation and current opponent. Reuse action values
    across candidate distributions. No cached Stage 3A choices or future observations.
    """
    t = time.perf_counter()
    allowed = engine.markov[idx] > 0
    post = np.unique(engine.next[idx, allowed])
    assert engine.hitter[idx] == 1 and len(post)
    q = engine.policy(ANCHOR, opp) if belief is None else continuation(engine,belief)
    win, _, _ = engine.trials(np.repeat(post, budget), q, rng)
    win = win.reshape(len(post), budget)
    resolved = (win >= 0).sum(1)
    if (resolved == 0).any():
        raise RuntimeError('unresolved planning state')
    v = np.zeros(engine.ns)
    v[post] = (win == 0).sum(1) / resolved
    scores = (engine.candidate[:, idx] * v[engine.next[idx]]).sum(1)
    choice = int(np.argmax(scores))
    anchor = STYLES.index(ANCHOR)
    if np.isclose(scores[anchor], scores[choice], atol=1e-12, rtol=0):
        choice = anchor
    result = {
        'candidate_win_probability': dict(zip(CANDIDATES, map(float, scores))),
        'selected_strategy': CANDIDATES[choice],
        'conditional_on_continuation': True,
        'rollout_continuation': ANCHOR,
        'planning_budget_per_post_state': budget,
        'post_states': int(len(post)),
        'rollouts': int(win.size),
        'capped_rollouts': int((win < 0).sum()),
        'action_values': {z: float(v[engine.next[idx, j]]) for j, z in enumerate(LABELS) if allowed[j]},
        'planning_ms': (time.perf_counter()-t)*1000,
    }
    if detail:
        pos={int(x):i for i,x in enumerate(post)}
        result['action_samples']={z:{'attempted':budget,'resolved':int(resolved[pos[int(engine.next[idx,j])]]),
            'wins':int((win[pos[int(engine.next[idx,j])]]==0).sum())}
            for j,z in enumerate(LABELS) if allowed[j]}
    return result, engine.candidate[choice, idx]

class LiveMatch:
    def __init__(self, engine, seed, config, initial_server=1, deployment=None, opponent_model="known"):
        if type(seed) is not int or not 0 <= seed < 2**32:
            raise ValueError('seed must be an integer from 0 to 4294967295')
        self.e = engine
        self.seed = seed
        self.config = config_of(config)
        if opponent_model not in MODES or deployment and opponent_model!='known':
            raise ValueError('invalid opponent model')
        self.opponent_model=opponent_model
        self.belief=initial()
        self.observations=0
        self.belief_history=[]
        self.previous_index=None
        streams = np.random.SeedSequence(seed).spawn(3)
        self.rng, self.meta_rng, self.plan_rng = [np.random.default_rng(s) for s in streams]
        self.score = [0, 0]
        if type(initial_server) is not int or initial_server not in (1,2):
            raise ValueError('invalid initial server')
        self.initial_server = initial_server
        self.deployment = deepcopy(deployment)
        self.archive = None
        self.archive_error = None
        self.server = initial_server-1
        self.revision = 0
        self.rallies = []
        self.round_log = []
        self.invalid_reason = None
        self.total_shots = 0
        self.searches = 0
        self.total_rollouts = 0
        self.last = None
        self.start_rally()

    def draft(self, idx, n):
        e = self.e
        _, c, _, h = e.states[idx]
        pool = e.T['pools'][c]
        meta = deepcopy(pool[int(self.meta_rng.integers(len(pool)))])
        return dict(stroke=n, hitter=h+1, type=c, state=key_of(e.states[idx]), sampled_metadata=meta)

    def start_rally(self):
        self.idx = self.e.starts[self.server]
        self.pending = self.draft(self.idx, 1)
        self.rally = dict(rally=len(self.rallies)+1, server=self.server+1, winner=None,
                          score_before=self.score.copy(), score_after=self.score.copy(), strokes=[])

    @property
    def game_over(self):
        p = self.score
        return self.invalid_reason is not None or score_over(p)

    def snapshot(self):
        return dict(schema=SCHEMA, kernel_sha256=self.e.digest, seed=self.seed, revision=self.revision,
                    initial_server=self.initial_server, opponent_model=self.opponent_model, style_belief=to_dict(self.belief), observations=self.observations, deployment=deepcopy(self.deployment), replay_audit=replay_audit(self),
                    archive=self.archive, archive_error=self.archive_error, invalid_reason=self.invalid_reason, round_log=deepcopy(self.round_log),
                    config=self.config.copy(), score=self.score.copy(), game_over=self.game_over,
                    rally=deepcopy(self.rally), pending=deepcopy(self.pending), completed_rallies=len(self.rallies),
                    total_shots=self.total_shots, searches=self.searches, total_rollouts=self.total_rollouts,
                    last=deepcopy(self.last))

    def advance(self, raw_config):
        if self.pending is None:
            raise ValueError('rally ended; start the next rally')
        c = config_of(raw_config, self.config)
        if self.deployment and c != self.config:
            raise ValueError('部署配置已锁定，请新建自由对局修改配置')
        if len(self.rally['strokes']) >= CAP:
            raise ValueError('rally reached the 150-stroke cap; no point awarded. Start a new match.')
        t = time.perf_counter()
        e, idx = self.e, self.idx
        ev = deepcopy(self.pending)
        _, _, _, h = e.states[idx]
        prior=self.rally['strokes'][-1] if self.rally['strokes'] else None
        ev['perception']=dict(previous=e.states[idx][0],current=e.states[idx][1],
            model_stroke=int(e.states[idx][2]),actual_stroke=ev['stroke'],hitter=h+1,opponent=c['opponent'],
            phase='serve' if ev['stroke']==1 else 'early' if ev['stroke']<=4 else 'middle' if ev['stroke']<=8 else 'extended',
            score_before=self.score.copy())
        if h==1 and prior and 'opponent_prediction' in prior:
            ev['observed_opponent']=dict(prediction=prior['opponent_prediction'],actual=ev['type'],
                probability=prior['opponent_prediction'][ev['type']],predicted_from=prior['state'])
        # Update only when the previously sampled P2 reply becomes an actual committed observation.
        if self.opponent_model=='infer' and h==1 and prior and ev['type'] in LABELS:
            self.belief=observe(e,self.belief,self.previous_index,ev['type'])
            self.observations+=1
        ev['opponent_model']=self.opponent_model
        ev['style_belief']=to_dict(self.belief)
        ev['observations']=self.observations
        ev.update(config=c.copy(), training_support=int(e.support_n[idx]), count_source=e.source[idx],
                  terminal_probabilities=dict(zip(['continue','p1_win','p2_win'],map(float,e.events[idx]))))
        result = int(self.rng.choice(3, p=e.events[idx]))
        telemetry = dict(rally=self.rally['rally'], stroke=ev['stroke'], hitter=h+1, state=ev['state'],
                         search_ms=0., rollouts=0, decision=None)
        if result:
            adjudication=award(self.score,result,h+1)
            ev.update(outcome='P'+str(result), next_hitter=None, point_award=adjudication)
            self.pending = None
            self.score=adjudication['score_after'].copy()
            self.rally.update(winner=result, score_after=self.score.copy(), point_award=deepcopy(adjudication))
            self.server = adjudication['next_server']-1
        elif ev['stroke'] >= CAP:
            # Match the batch engine: the cap is NOT a point or a valid completed game.
            self.invalid_reason='rally_cap'
            ev.update(outcome='invalid',next_hitter=None)
            self.pending=None
            self.rally['invalid_reason']=self.invalid_reason
        else:
            ev.update(outcome='continue', next_hitter=2-h, markov_next=prob_dict(e.markov[idx]),
                      rf_next_raw=prob_dict(e.rf[idx]), baseline_hybrid_next=prob_dict(e.hybrid[idx]))
            if h == 1 and c['policy'] == 'Adaptive':
                try:
                    dec, q = local_plan(e, idx, c['opponent'], c['budget'], self.plan_rng, detail=True, belief=self.belief if self.opponent_model=='infer' else None)
                except RuntimeError:
                    # No resolved MC continuation for at least one supported action.
                    self.invalid_reason='unresolved_planning'
                    ev.update(outcome='invalid',next_hitter=None)
                    self.pending=None
                    self.rally['invalid_reason']=self.invalid_reason
                    q=None
                if q is not None:
                    ev['decision'] = dec
                    ev['decision_evidence'] = explain_draw(e,idx,dec,q)
                    telemetry.update(search_ms=dec['planning_ms'], rollouts=dec['rollouts'], decision=dec['selected_strategy'])
            else:
                q = e.policy(c['policy'] if c['policy']!='Adaptive' else ANCHOR, c['opponent'])[idx]
                if h == 1:
                    ev['fixed_policy'] = c['policy']
            if q is not None:
                ev['executed_next_distribution'] = prob_dict(q)
                if h == 0:
                    ev['opponent_prediction'] = prob_dict(forecast(e,idx,self.belief) if self.opponent_model=='infer' else q)
                j = int(self.rng.choice(len(LABELS), p=q))
                assert e.markov[idx,j] > 0
                ev['sampled_next_type'] = LABELS[j]
                self.previous_index=idx
                self.idx = int(e.next[idx,j])
                self.pending = self.draft(self.idx, ev['stroke']+1)
        self.config = c
        self.total_shots += 1
        self.searches += int(telemetry['rollouts']>0)
        self.total_rollouts += telemetry['rollouts']
        telemetry['compute_ms'] = (time.perf_counter()-t)*1000
        ev['telemetry'] = telemetry
        self.last = telemetry
        self.rally['strokes'].append(ev)
        if result:
            self.rallies.append(deepcopy(self.rally))
            r=self.rally
            self.round_log.append(dict(rally=r['rally'],winner=r['winner'],score=r['score_after'].copy(),
                strokes=len(r['strokes']),searches=sum(1 for x in r['strokes'] if 'decision' in x),
                rollouts=sum(x['telemetry']['rollouts'] for x in r['strokes'])))
        self.revision += 1
        return self.snapshot()

    def next_rally(self):
        if self.pending is not None or self.game_over:
            raise ValueError('cannot start another rally yet')
        self.start_rally()
        self.last = None
        self.revision += 1
        return self.snapshot()

    def export(self):
        ongoing = [] if self.pending is None and not self.invalid_reason else [deepcopy(self.rally)]
        return {**self.snapshot(), 'rallies':deepcopy(self.rallies)+ongoing,
                'score_final':self.score.copy() if self.game_over and not self.invalid_reason else None,
                'score_rule':'21 points, win by 2, cap 30, point winner serves',
                'note':'Conditional model estimates; sampled metadata and spatial animation are illustrative.'}
