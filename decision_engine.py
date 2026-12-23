# -*- coding: utf-8 -*-
"""State-conditioned Monte Carlo tactical planning using the Stage 2 kernel.

One state describes the last *completed* stroke (prev, current, phase index, hitter).
A terminal/continuation event occurs before the receiving player chooses a response.
Only conditional response technique probabilities are altered by tactical policies.
"""
from pathlib import Path
from collections import deque, Counter
import json, hashlib, time
import numpy as np

ROOT = Path(__file__).resolve().parent
KERNEL_PATH = ROOT / 'results_v2_stage2' / 'simulation_kernel.json'
LABELS = ['NET','LIFT','CLEAR','ATTACK','DROP','DRIVE']
STYLES = ['Balanced','Attack','Control']
POLICIES = ['Markov','Balanced','Attack','Control','Adaptive']
CANDIDATES = STYLES + [z+' focus' for z in LABELS]
WEIGHTS = np.array([[1,1,1,1,1,1], [1,.75,1,2,1,1.3], [1.6,1,1.3,.75,1.6,1]], dtype=float)
MIX = .35
ANCHOR = 'Attack'  # pre-specified, motivated by Stage 2 experiments, not Stage 3 evaluation
CAP = 150
SCHEMA = 'shuttlelab-decision-v1'

def phase(n):
    return '1' if n == 1 else '2-3' if n <= 3 else '4-7' if n <= 7 else '8+'

def normalized(q):
    q = np.asarray(q, dtype=float)
    return q / q.sum() if q.sum() else q

def key_of(s):
    p,c,n,h=s
    return f'{p}|{c}|{n}|{h+1}'

def dump(path, obj):
    Path(path).write_text(json.dumps(obj, ensure_ascii=False, indent=2, allow_nan=False),encoding='utf-8')

class Engine:
    def __init__(self, path=KERNEL_PATH, mix=MIX):
        self.path = Path(path)
        raw = self.path.read_bytes()
        self.digest = hashlib.sha256(raw).hexdigest()
        self.T = json.loads(raw)
        self.mix = mix
        self.states = []
        self.index = {}
        self.starts = [self.add(('START','SERVE',1,h)) for h in (0,1)]
        # Enumerate reachable states under the common empirical support, not future observations.
        for s in self.states:
            p,c,n,h = s
            counts,_,_ = self.distribution(s)
            for i,z in enumerate(LABELS):
                if counts[i]>0:
                    self.add((c,z,min(n+1,8),1-h))
        self.ns = len(self.states)
        self.hitter = np.array([s[3] for s in self.states])
        self.events = np.zeros((self.ns,3)) # continue, P1 point, P2 point
        self.next = np.zeros((self.ns,6), dtype=np.int32)
        self.markov = np.zeros((self.ns,6))
        self.rf = np.zeros((self.ns,6))
        self.hybrid = np.zeros((self.ns,6))
        self.support_n = np.zeros(self.ns, dtype=int)
        self.source = []
        for i,s in enumerate(self.states):
            p,c,n,h = s
            counts,term,source = self.distribution(s)
            self.source.append(source)
            self.support_n[i] = int(counts.sum()+sum(term))
            self.events[i] = normalized([counts.sum(),term[h],term[1-h]])
            a = normalized(counts)
            r = np.array(self.rf_prob(s))
            self.markov[i] = a
            self.rf[i] = r
            self.hybrid[i] = normalized(((1-mix)*a+mix*r)*(counts>0))
            for j,z in enumerate(LABELS):
                if counts[j]>0:self.next[i,j]=self.index[(c,z,min(n+1,8),1-h)]
        self.style = np.stack([self.reweight(self.hybrid,w) for w in WEIGHTS])
        focus=np.ones((6,6)); np.fill_diagonal(focus,2.)
        self.candidate=np.concatenate([self.style,np.stack([self.reweight(self.hybrid,w) for w in focus])])
        self.cont_ids = np.flatnonzero((self.hitter==1)&(self.events[:,0]>0))
        self.p2_ids = np.flatnonzero((self.hitter==0)&(self.events[:,0]>0))
        self.check()

    def add(self,s):
        if s not in self.index:
            self.index[s]=len(self.states)
            self.states.append(s)
        return self.index[s]

    def distribution(self,s):
        p,c,n,h=s
        q=self.T['second'].get(f'{p}|{c}|{phase(n)}',{})
        source='second'
        if sum(q.values())<8:
            q=self.T['first'].get(c,{})
            source='first'
        if not q:
            q=self.T['global'];source='global'
        return np.array([q.get(z,0) for z in LABELS],dtype=float),[q.get('HIT_WIN',0),q.get('RECV_WIN',0)],source

    def rf_prob(self,s):
        p,c,n,h=s
        for table,k in [('rf2',f'{p}|{c}|{phase(n)}'),('rf1p',f'{c}|{phase(n)}'),('rf1',c)]:
            item=self.T[table].get(k)
            if item and item[0]>=8:return item[1]
        return self.T['rf_global']

    @staticmethod
    def reweight(probs,weights):
        q=probs*weights
        den=q.sum(axis=1,keepdims=True)
        return np.divide(q,den,out=np.zeros_like(q),where=den>0)

    def check(self):
        assert np.allclose(self.events.sum(1),1)
        act=self.events[:,0]>0
        for q in [self.markov,self.hybrid,*self.candidate]:
            assert np.all(q>=0) and np.allclose(q[act].sum(1),1)
            assert not np.any(q[self.markov==0]>0)
        for i,s in enumerate(self.states):
            for j in np.flatnonzero(self.markov[i]):
                a=self.states[self.next[i,j]]
                assert a[:3]==(s[1],LABELS[j],min(s[2]+1,8)) and a[3]==1-s[3]

    def policy(self, ours, opp, choice=None):
        q=self.style[STYLES.index(opp)].copy()
        if ours=='Markov':
            q[self.cont_ids]=self.markov[self.cont_ids]
        elif ours=='Adaptive':
            if choice is None:raise ValueError('Adaptive requires a planned strategy table')
            i=self.cont_ids
            q[i]=self.candidate[choice[i],i]
        else:
            q[self.cont_ids]=self.style[STYLES.index(ours),self.cont_ids]
        return q

    def cdf(self, q):
        c=np.cumsum(q,axis=1)
        # Saturate from the last supported technique, so roundoff cannot sample an unsupported tail.
        last=np.max(np.where(q>0,np.arange(q.shape[1]),-1),axis=1)
        c[np.arange(q.shape[1])[None,:]>=last[:,None]]=1.
        return c

    def trials(self, initial, q, rng, cap=CAP, include_stats=False):
        """Independent draws, terminated rallies only; unresolved marked -1 (never a fake winner)."""
        ids=np.asarray(initial,dtype=np.int32).copy()
        m=len(ids); win=np.full(m,-1,dtype=np.int8); lens=np.zeros(m,dtype=np.int16)
        active=np.arange(m); cdf=self.cdf(q)
        stats=np.zeros((m,2,6),dtype=np.int16) if include_stats else None
        visits=[]
        for step in range(1,cap+1):
            if not len(active):break
            s=ids[active];prob=self.events[s]
            u=rng.random(len(s))
            ends=u>=prob[:,0]
            reached=active[ends]
            win[reached]=(u[ends]>=prob[ends,0]+prob[ends,1]).astype(np.int8)
            lens[reached]=step
            active=active[~ends];s=s[~ends]
            if not len(active):break
            j=(rng.random(len(s))[:,None]>=cdf[s]).sum(1).clip(0,5)
            if include_stats:
                np.add.at(stats,(active,1-self.hitter[s],j),1)
                yes=self.hitter[s]==1
                visits.append((active[yes].copy(),s[yes].copy()))
            ids[active]=self.next[s,j]
        lens[win<0]=cap
        if include_stats:
            valid=win>=0
            visit_counts=np.zeros(self.ns,dtype=np.int64)
            for who,state in visits:
                visit_counts+=np.bincount(state[valid[who]],minlength=self.ns)
            stats={'shots':stats[valid].sum(0),'decision_visits':visit_counts}
        return win,lens,stats

    def exact(self,q):
        """Independent Bellman evaluation for fixed stationary policy (not used for selection)."""
        v=np.zeros(self.ns)
        for _ in range(3000):
            new=self.events[:,1]+self.events[:,0]*np.sum(q*v[self.next],axis=1)
            if np.max(np.abs(new-v))<1e-12:return new
            v=new
        raise RuntimeError('Value iteration did not converge')

    def planning(self,opp,budget=1024,seed=4101):
        """Stratified MC rollouts: evaluate every reachable post-response state under frozen Attack
        continuation for P1 and specified opponent. A weighted expectation combines action values.
        Reuse the same sampled action outcomes across nine candidate tactical distributions.
        Planning RNG is separate from all subsequent experiments.
        """
        t=time.perf_counter()
        q=self.policy(ANCHOR,opp)
        candidates=self.cont_ids
        post=np.unique(self.next[candidates][self.markov[candidates]>0])
        initial=np.repeat(post,budget)
        w,_,_=self.trials(initial,q,np.random.default_rng(seed))
        w=w.reshape(len(post),budget);resolved=(w>=0).sum(1)
        if np.any(resolved==0):raise RuntimeError('No resolved rollouts for a state')
        values=np.zeros(self.ns);values[post]=(w==0).sum(1)/resolved
        # Scores are P1 point probabilities conditional on the rally continuing to P1's response.
        scores=np.sum(self.candidate*values[self.next][None,:,:],axis=2).T
        choice=np.argmax(scores,axis=1).astype(np.int8)
        # Tie -> retain anchor (fixed prior, no evaluation-set tuning).
        a=STYLES.index(ANCHOR)
        choice[np.isclose(scores[:,a],scores.max(1),atol=1e-12,rtol=0)]=a
        choice[self.hitter==0]=a
        exact_cont=self.exact(q)
        exact_scores=np.sum(self.candidate*exact_cont[self.next][None,:,:],axis=2).T
        err=scores[candidates]-exact_scores[candidates]
        regret=exact_scores[candidates].max(1)-exact_scores[candidates,choice[candidates]]
        return {'opponent':opp,'budget':budget,'seed':seed,'choice':choice,'scores':scores,
                'rollout_values':values,'post_states':len(post),'rollouts':len(initial),
                'capped_rollouts':int((w<0).sum()),'planning_seconds':time.perf_counter()-t,
                'mc_mae':float(np.mean(np.abs(err))),'mean_selection_regret':float(regret.mean()),
                'choice_counts':{CANDIDATES[j]:int((choice[candidates]==j).sum()) for j in range(len(CANDIDATES))}}

    def resolved_trials(self,initial,q,rng,include_stats=False):
        # Caps are reported. Re-draw unresolved paths, rather than scoring a fabricated winner.
        win,lens,stats=self.trials(initial,q,rng,include_stats=include_stats)
        capped=0
        for _ in range(30):
            mask=win<0
            if not mask.any():return win,lens,stats,capped
            capped+=int(mask.sum())
            wi,le,st=self.trials(np.asarray(initial)[mask],q,rng,include_stats=include_stats)
            if include_stats:
                for k in stats:stats[k]+=st[k]
            win[mask]=wi;lens[mask]=le
        raise RuntimeError('Too many unresolved rallies')

    def single_games(self,q,rng,n):
        scores=np.zeros((n,2),int)
        servers=np.arange(n)%2; active=np.ones(n,bool);capped=0
        for _ in range(59):
            i=np.flatnonzero(active)
            if not len(i):break
            winners,_,_,cp=self.resolved_trials(np.asarray(self.starts)[servers[i]],q,rng)
            capped+=cp
            scores[i,winners]+=1
            servers[i]=winners
            p=scores[i];end=((p.max(1)>=21)&(np.abs(p[:,0]-p[:,1])>=2))|(p.max(1)>=30)
            active[i[end]]=False
        assert not active.any()
        return scores,capped

    def trace_rally(self,server,opp,ours,rng,plan=None,score_before=None,meta_rng=None):
        """JSON event stream for the future 3D renderer; metadata is sampled, not calibrated geometry."""
        q=self.policy(ours,opp,None if plan is None else plan['choice'])
        idx=self.starts[server];events=[]
        if meta_rng is None:meta_rng=np.random.default_rng(9841)
        for n in range(1,CAP+1):
            p,c,_,h=self.states[idx]
            # Independent metadata RNG: preserves the state simulation stream if visuals are changed.
            pool=self.T['pools'][c]
            meta=pool[int(meta_rng.integers(len(pool)))]
            event={"stroke":n,"hitter":h+1,"type":c,"state":key_of(self.states[idx]),
                   "sampled_metadata":meta,"terminal_probabilities":{"continue":float(self.events[idx,0]),"p1_win":float(self.events[idx,1]),"p2_win":float(self.events[idx,2])},
                   "next_hitter":2-h}
            result=int(rng.choice(3,p=self.events[idx]))
            if result:
                event.update(outcome='P'+str(result),next_hitter=None)
                events.append(event)
                return {'server':server+1,'winner':result,'score_before':score_before,'strokes':events}
            event['outcome']='continue'
            event['markov_next']={z:float(v) for z,v in zip(LABELS,self.markov[idx])}
            event['rf_next_raw']={z:float(v) for z,v in zip(LABELS,self.rf[idx])}
            event['baseline_hybrid_next']={z:float(v) for z,v in zip(LABELS,self.hybrid[idx])}
            event['executed_next_distribution']={z:float(v) for z,v in zip(LABELS,q[idx])}
            if h==1 and ours=='Adaptive':
                event['decision']={'candidate_win_probability':{z:float(v) for z,v in zip(CANDIDATES,plan['scores'][idx])},
                                   'selected_strategy':CANDIDATES[int(plan['choice'][idx])],
                                   'conditional_on_continuation':True,'rollout_continuation':ANCHOR,
                                   'planning_budget_per_post_state':plan['budget']}
            if h==0:
                event['opponent_prediction']={z:float(v) for z,v in zip(LABELS,q[idx])}
            j=int(rng.choice(6,p=q[idx]));event['sampled_next_type']=LABELS[j]
            events.append(event);idx=int(self.next[idx,j])
        raise RuntimeError('Trace hit cap without termination; try another seed.')

    def trace_game(self,opp,ours,seed,plan=None):
        # Trace already sampled from the actual model; the rendering layer must NOT decide points.
        rng=np.random.default_rng(seed);meta_rng=np.random.default_rng(seed+100000);score=[0,0];rallies=[];server=0
        for i in range(59):
            r=self.trace_rally(server,opp,ours,rng,plan,score.copy(),meta_rng)
            server=r['winner']-1;score[server]+=1;r['score_after']=score.copy();r['rally']=i+1
            rallies.append(r)
            if (max(score)>=21 and abs(score[0]-score[1])>=2) or max(score)>=30:break
        return {'schema':SCHEMA,'kernel_sha256':self.digest,'seed':seed,'opponent':opp,'player1_policy':ours,
                'score_rule':'21 points; win by 2; cap 30; point winner serves next',
                'coordinate_note':'Source categorical area codes; sampled metadata, no calibrated world coordinates or measured trajectories.',
                'score_final':score,'winner':1+int(score[1]>score[0]),'rallies':rallies}

    def export_policy(self,plans):
        rows=[]
        for i,s in enumerate(self.states):
            row={'id':i,'key':key_of(s),'prev':s[0],'current':s[1],'stroke_index_clipped':s[2],'hitter':s[3]+1,
                 'sample_count':int(self.support_n[i]),'count_source':self.source[i],
                 'event_probs':self.events[i].tolist(),'next_ids':[int(j) if self.markov[i,k]>0 else None for k,j in enumerate(self.next[i])],
                 'markov':self.markov[i].tolist(),'rf_raw':self.rf[i].tolist(),'hybrid':self.hybrid[i].tolist(),
                 'styles':{name:self.candidate[j,i].tolist() for j,name in enumerate(CANDIDATES)}}
            if i in self.cont_ids:
                row['adaptive']={name:{'strategy':CANDIDATES[int(pl['choice'][i])],'scores':pl['scores'][i].tolist()} for name,pl in plans.items()}
            rows.append(row)
        return {'schema':SCHEMA,'kernel_sha256':self.digest,'labels':LABELS,'styles':STYLES,'candidates':CANDIDATES,'event_order':['continue','P1_win','P2_win'],
                'state_starts':self.starts,'phase_note':'Stroke index clipped at 8; Stage 2 phase preserved, alternating hitter.',
                'blend':self.mix,'anchor_policy':ANCHOR,'planning':{name:summary_plan(pl) for name,pl in plans.items()},'states':rows,
                'pools':self.T['pools']}

def summary_plan(pl):
    return {k:v for k,v in pl.items() if k not in ('choice','scores','rollout_values')}
