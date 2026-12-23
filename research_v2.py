# -*- coding: utf-8 -*-
"""ShuttleLab V2 stage 2: frozen-protocol ablation and statistical rally experiments."""
from pathlib import Path
from collections import Counter, defaultdict
from functools import lru_cache
import json, math, random, time
import numpy as np
import pandas as pd
from sklearn.model_selection import GroupKFold
from threadpoolctl import threadpool_limits
from train_v2 import load, split_rallies, make_samples, make_model, report_scores, LABELS, IDX, y, aligned_prob
from experiment import phase, SEED
ROOT=Path(__file__).resolve().parent
OUT=ROOT/'results_v2_stage2'
OUT.mkdir(exist_ok=True)
N=1000
SIM_SEEDS=[2026,2027,2028,2029,2030]
MODEL='RF-expanded-8'
BLEND=.35
ATTACK_GRID=[.5,.75,1.,1.25,1.5,2.,2.5,3.]
MIX_GRID=[0.,.25,.35,.5,.75,1.]
TERMINALS=['HIT_WIN','RECV_WIN']
SHOT_TYPES=['SERVE']+LABELS
ABLATIONS={'Full':set(), 'No extended history':{'prev3','prev_subtype','shot_count_log'},
           'No spatial features':{'zone','prev_zone','hit_area','player_location_area','opponent_location_area'},
           'No technical details':{'shot_subtype','hit_height','landing_height','backhand','aroundhead'},
           'Basic features':None}
STYLES={'Balanced':{},'Attack':{'ATTACK':2.,'DRIVE':1.3,'LIFT':.75},
        'Control':{'NET':1.6,'DROP':1.6,'CLEAR':1.3,'ATTACK':.75}}

def feature(rows, ablation):
    if ABLATIONS[ablation] is None:return [r['base'] for r in rows]
    drop=ABLATIONS[ablation]
    return [{k:v for k,v in r['full'].items() if k not in drop} for r in rows]

def prob_model(model, features):
    q=model.predict_proba(features);p=np.zeros((len(features),len(LABELS)))
    for i,l in enumerate(model.classes_):p[:,IDX[l]]=q[:,i]
    return p

def ablation_experiment(train):
    groups=np.array([r['match'] for r in train]);splits=list(GroupKFold(n_splits=4).split(train,y(train),groups))
    records=[]
    # Same RF architecture, same folds, only features change. Entire experiment is training-side.
    for ab in ABLATIONS:
        print('消融实验:',ab,flush=True)
        for fold,(a,b) in enumerate(splits,1):
            tr=[train[i] for i in a];va=[train[i] for i in b]
            assert not {r['match'] for r in tr}&{r['match'] for r in va}
            with threadpool_limits(limits=2):
                model=make_model(MODEL).fit(feature(tr,ab),y(tr))
                p=prob_model(model,feature(va,ab))
            records.append({'variant':ab,'fold':fold,'seed':SEED,**report_scores(y(va),p)})
    # Repeat full model seeds over the *same* grouped folds for model randomness only.
    repeat=[{'variant':r['variant'],'fold':r['fold'],'seed':r['seed'],'macro_f1':r['macro_f1'],'accuracy':r['accuracy'],'top2_accuracy':r['top2_accuracy'],'log_loss':r['log_loss']} for r in records if r['variant']=='Full']
    for seed in [2027,2028]:
        print('模型随机种子稳定性:',seed,flush=True)
        for fold,(a,b) in enumerate(splits,1):
            tr=[train[i] for i in a];va=[train[i] for i in b]
            with threadpool_limits(limits=2):
                model=make_model(MODEL).set_params(classifier__random_state=seed).fit(feature(tr,'Full'),y(tr))
                p=prob_model(model,feature(va,'Full'))
            repeat.append({'variant':'Full','fold':fold,'seed':seed,**report_scores(y(va),p)})
    return pd.DataFrame(records),pd.DataFrame(repeat)

def is_clean(r):
    a=r['shots']
    return a[0]['stroke']=='SERVE' and all(q['stroke'] in LABELS for q in a[1:]) and r['winner'] in ['A','B']

def state(prev,cur,n):return (prev,cur,phase(n))
def pkey(cur,n):return (cur,phase(n))

def fit_sim(clean_train,model):
    second=defaultdict(Counter);first=defaultdict(Counter);global_c=Counter()
    # Pool joint training records for next-stage trajectory and technique metadata.
    pools=defaultdict(list)
    for r in clean_train:
        a=r['shots']
        for i,z in enumerate(a):
            n=i+1;cur=z['stroke'];prev=a[i-1]['stroke'] if i else 'START'
            target=a[i+1]['stroke'] if n<len(a) else ('HIT_WIN' if r['winner']==z['player'] else 'RECV_WIN')
            second[state(prev,cur,n)][target]+=1
            first[cur][target]+=1;global_c[target]+=1
            # Keep physically uncalibrated source area indices; do not use camera coordinates as world coordinates.
            poolitem={'shot_type':str(z['type']),'zone':int(z['zone'])}
            for k in ['hit_area','player_location_area','opponent_location_area','hit_height','landing_height']:
                q=z.get(k);poolitem[k]=None if pd.isna(q) else int(q)
            pools[cur].append(poolitem)
    rows,_=make_samples(clean_train)
    with threadpool_limits(limits=2):
        probs=aligned_prob(model,rows,MODEL)
    # Marginalize the full RF probabilities over observed training features in each state.
    # This avoids inventing spatial fields for a synthetic rally or using future features.
    a=defaultdict(list);b=defaultdict(list);c=defaultdict(list)
    for row,p in zip(rows,probs):
        f=row['base'];a[(f['prev2'],f['prev1'],f['phase'])].append(p)
        b[(f['prev1'],f['phase'])].append(p);c[f['prev1']].append(p)
    return {'second':dict(second),'first':dict(first),'global':global_c,'pools':dict(pools),
            'rf2':{k:(len(v),np.mean(v,axis=0).tolist()) for k,v in a.items()},
            'rf1p':{k:(len(v),np.mean(v,axis=0).tolist()) for k,v in b.items()},
            'rf1':{k:(len(v),np.mean(v,axis=0).tolist()) for k,v in c.items()},
            'rf_global':probs.mean(axis=0).tolist()}

def get_counts(T,prev,cur,n):
    q=T['second'].get(state(prev,cur,n),{})
    if sum(q.values())<8:q=T['first'].get(cur,{})
    return q if q else T['global']

def rf_probs(T,prev,cur,n):
    for table,k in [('rf2',state(prev,cur,n)),('rf1p',pkey(cur,n)),('rf1',cur)]:
        item=T[table].get(k)
        if item and item[0]>=8:return item[1]
    return T['rf_global']

def make_simulator(T,mix,style):
    # Kernel caches terminal / continuation outcomes and supported conditional actions.
    @lru_cache(maxsize=None)
    def kernel(prev,cur,ph,change):
        n={'1':1,'2-3':2,'4-7':4,'8+':8}[ph]
        q=get_counts(T,prev,cur,n);c=[q.get(z,0) for z in LABELS];cont=sum(c)
        terminal=[q.get(z,0) for z in TERMINALS]
        if cont==0:return (cont,*terminal),()
        rf=rf_probs(T,prev,cur,n)
        w=[((1-mix)*v/cont+mix*rf[i])*(style.get(LABELS[i],1.) if change else 1.) if v>0 else 0. for i,v in enumerate(c)]
        if not sum(w):w=c
        return (cont,*terminal),tuple(w)
    def rally(rng,server,details=False):
        # SERVE is explicit; no generated rally starts with OTHER or a non-serve shot.
        prev='START';cur='SERVE';hitter=server;path=[]
        for n in range(1,151):
            if details:path.append((cur,hitter))
            events,weights=kernel(prev,cur,phase(n),hitter==1)
            event=rng.choices((0,1,2),weights=events,k=1)[0]
            if event:
                win=hitter if event==1 else 1-hitter
                return win,n,path
            prev,cur=cur,rng.choices(LABELS,weights=weights,k=1)[0]
            hitter=1-hitter
        return None,150,path
    return rally

def batch(T,mix,style,seed,n=N):
    sim=make_simulator(T,mix,style);rng=random.Random(seed)
    wins=0;server_w=0;lengths=[];shots=Counter();capped=0
    # Equal starting service opportunities; retain resolved draws and count capped attempts.
    for i in range(n):
        server=i%2
        for attempt in range(50):
            win,l,path=sim(rng,server,True)
            if win is not None:break
            capped+=1
        else:raise RuntimeError('Cannot generate terminating rallies.')
        wins+=int(win==0);server_w+=int(win==server);lengths.append(l)
        shots.update(s for s,_ in path if s!='SERVE')
    return {'seed':seed,'rallies':n,'p1_win':wins/n,'server_win':server_w/n,'mean_length':float(np.mean(lengths)),
            'median_length':float(np.median(lengths)),'q90_length':float(np.quantile(lengths,.9)),
            'capped_attempts':capped},lengths,shots

def empirical_ks(a,b):
    x=np.sort(np.array(a));z=np.sort(np.array(b));g=np.sort(np.unique(np.r_[x,z]))
    return float(np.max(np.abs(np.searchsorted(x,g,side='right')/len(x)-np.searchsorted(z,g,side='right')/len(z))))

def jsd(a,b):
    p=np.array([a.get(k,0) for k in LABELS],dtype=float);q=np.array([b.get(k,0) for k in LABELS],dtype=float)
    p/=p.sum();q/=q.sum();m=(p+q)/2
    def kl(x):
        sel=x>0
        return float(np.sum(x[sel]*np.log2(x[sel]/m[sel])))
    return .5*(kl(p)+kl(q))

def validation_metrics(lengths,shots,true_l,true_s):
    return {'mean_length':float(np.mean(lengths)),'median_length':float(np.median(lengths)),
            'q90_length':float(np.quantile(lengths,.9)),'ks_length':empirical_ks(lengths,true_l),
            'js_shot':jsd(shots,true_s)}

def dump_kernel(T):
    # JSON of empirical simulation model for later integration. Tuple keys use safe delimiter.
    safe={}
    for k,v in T.items():
        if k in ['second','rf2','rf1p']:safe[k]={'|'.join(key):val for key,val in v.items()}
        else:safe[k]=v
    (OUT/'simulation_kernel.json').write_text(json.dumps(safe,ensure_ascii=False,separators=(',',':')),encoding='utf-8')

def main():
    t=time.time()
    _,rallies,_=load();tr,te=split_rallies(rallies);train,_=make_samples(tr)
    print('保留原比赛划分: 8场训练、3场测试',flush=True)
    ab,rep=ablation_experiment(train)
    ab.to_csv(OUT/'ablation_folds.csv',index=False)
    summary=ab.groupby('variant',sort=False)[['macro_f1','accuracy','top2_accuracy','log_loss']].agg(['mean','std'])
    summary.columns=['_'.join(v) for v in summary.columns];summary=summary.reset_index()
    summary.to_csv(OUT/'ablation_summary.csv',index=False)
    rep.to_csv(OUT/'model_seed_repeats.csv',index=False)
    print(summary.to_string(index=False),flush=True)
    # Frozen stage-1 architecture; refit on the same training side to avoid serialized version mismatch.
    with threadpool_limits(limits=2):model=make_model(MODEL).fit([r['full'] for r in train],y(train))
    ct=[r for r in tr if is_clean(r)];ce=[r for r in te if is_clean(r)]
    assert len(ct)==565 and len(ce)==192 and not {r['match'] for r in ct}&{r['match'] for r in ce}
    T=fit_sim(ct,model);dump_kernel(T)
    true_l=[len(r['shots']) for r in ce];true_s=Counter(z['stroke'] for r in ce for z in r['shots'][1:])
    real_server=float(np.mean([r['winner']==r['shots'][0]['player'] for r in ce]))
    print('仿真训练/独立验证回合:',len(ct),len(ce),flush=True)
    records_mix=[]; records_att=[];records_style=[];val=[];hist=[];all_val={}
    for mix in MIX_GRID:
        print('融合系数敏感性:',mix,flush=True);ls=[];ss=Counter();m=[]
        for seed in SIM_SEEDS:
            metrics,l,s=batch(T,mix,{},seed)
            records_mix.append({'mix':mix,**metrics});ls+=l;ss.update(s);m.append(metrics)
        vm=validation_metrics(ls,ss,true_l,true_s)
        val.append({'mix':mix,**vm,'server_win':float(np.mean([q['server_win'] for q in m]))})
        if mix in [0.,BLEND]:all_val[mix]=(ls,ss)
    for weight in ATTACK_GRID:
        print('进攻权重敏感性:',weight,flush=True)
        for seed in SIM_SEEDS:
            metrics,_,_=batch(T,BLEND,{'ATTACK':weight},seed)
            records_att.append({'attack_weight':weight,**metrics})
    for style,weights in STYLES.items():
        print('重复战术仿真:',style,flush=True)
        for seed in SIM_SEEDS:
            metrics,_,_=batch(T,BLEND,weights,seed)
            records_style.append({'strategy':style,**metrics})
    # Store exact empirical and model length counts, not just means.
    for name,ls in [('Held-out real',true_l),('Markov',all_val[0.][0]),('Hybrid',all_val[BLEND][0])]:
        for l,count in sorted(Counter(ls).items()):hist.append({'source':name,'strokes':l,'count':count})
    pd.DataFrame(hist).to_csv(OUT/'rally_length_counts.csv',index=False)
    pd.DataFrame(records_mix).to_csv(OUT/'mix_sensitivity_repeats.csv',index=False)
    pd.DataFrame(records_att).to_csv(OUT/'attack_weight_repeats.csv',index=False)
    pd.DataFrame(records_style).to_csv(OUT/'strategy_seed_repeats.csv',index=False)
    pd.DataFrame(val).to_csv(OUT/'simulation_validation.csv',index=False)
    pd.DataFrame(records_att).groupby('attack_weight').p1_win.agg(['mean','std']).reset_index().to_csv(OUT/'attack_weight_summary.csv',index=False)
    pd.DataFrame(records_style).groupby('strategy').p1_win.agg(['mean','std']).reset_index().to_csv(OUT/'strategy_summary.csv',index=False)
    shot_dist=[]
    for name,c in [('Held-out real',true_s),('Markov',all_val[0.][1]),('Hybrid',all_val[BLEND][1])]:
        for k in LABELS:shot_dist.append({'source':name,'stroke':k,'count':c.get(k,0),'fraction':c.get(k,0)/sum(c.values())})
    pd.DataFrame(shot_dist).to_csv(OUT/'shot_distribution.csv',index=False)
    data={'protocol':{'model':MODEL,'blend':BLEND,'n_per_seed':N,'seeds':SIM_SEEDS,'train_matches':sorted({r['match'] for r in tr}),'test_matches':sorted({r['match'] for r in te})},
          'data':{'predict_train_samples':len(train),'predict_train_rallies':len(tr),'predict_test_rallies':len(te),
                  'simulation_train_rallies':len(ct),'simulation_test_rallies':len(ce),'train_rallies_excluded_sim':len(tr)-len(ct),'test_rallies_excluded_sim':len(te)-len(ce)},
          'real':{'n_rallies':len(ce),'mean_length':float(np.mean(true_l)),'median_length':float(np.median(true_l)),'q90_length':float(np.quantile(true_l,.9)),'server_win':real_server},
          'ablation_summary':summary.to_dict('records'),'ablation_folds':ab.to_dict('records'),'model_seed_repeats':rep.to_dict('records'),
          'mix_repeats':records_mix,'attack_repeats':records_att,'strategy_repeats':records_style,'validation':val,'length_counts':hist,'shot_distribution':shot_dist,
          'seconds':round(time.time()-t,2)}
    (OUT/'stage2_results.json').write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding='utf-8')
    make_plots(data)
    print('阶段二结束:',OUT,flush=True)
    print('实际测试平均拍数/发球方得分率:',data['real'],flush=True)
    print(pd.DataFrame(val).round(4).to_string(index=False),flush=True)
    print(pd.DataFrame(records_style).groupby('strategy').p1_win.agg(['mean','std']).round(4).to_string(),flush=True)

def make_plots(d):
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    plt.rcParams.update({'font.family':'DejaVu Sans','axes.spines.top':False,'axes.spines.right':False,'font.size':10,'axes.titleweight':'bold',
                         'text.color':'#203646','axes.labelcolor':'#203646','axes.edgecolor':'#b8cbd4','xtick.color':'#526775','ytick.color':'#526775'})
    c=['#337ea8','#40a18a','#e1a24b'];fig,ax=plt.subplots(2,2,figsize=(12.7,8.2),layout='constrained')
    a=pd.DataFrame(d['ablation_summary']);labels=['Full','–History','–Spatial','–Technique','Basic']
    xx=np.arange(len(a));v=a.macro_f1_mean
    ax[0,0].bar(xx,v,yerr=a.macro_f1_std,capsize=4,color=['#40a18a']+['#9dbbcd']*4)
    ax[0,0].set_xticks(xx,labels,rotation=12,ha='right');ax[0,0].set_ylim(0,.65);ax[0,0].set_ylabel('Grouped CV Macro-F1')
    ax[0,0].set_title('A  Feature ablation (mean ± SD)',loc='left')
    for i,z in enumerate(v):ax[0,0].text(i,z+.052,f'{z:.3f}',ha='center',fontsize=9)
    m=pd.DataFrame(d['model_seed_repeats']);seeds=sorted(m.seed.unique())
    for k,s in enumerate(seeds):
        mm=m[m.seed==s].sort_values('fold');ax[0,1].plot(mm.fold,mm.macro_f1,'o-',lw=2,color=c[k],label=str(s))
    ax[0,1].set_xticks([1,2,3,4]);ax[0,1].set_xlabel('Match-group fold');ax[0,1].set_ylabel('Macro-F1');ax[0,1].set_ylim(0,.65)
    ax[0,1].legend(frameon=False,ncol=3,fontsize=9);ax[0,1].set_title('B  Forest seed stability',loc='left')
    v=pd.DataFrame(d['validation']);ax[1,0].plot(v['mix'],v.ks_length,'o-',color=c[0],lw=2,label='KS: rally length')
    ax[1,0].plot(v['mix'],v.js_shot,'s--',color=c[1],lw=2,label='JS: technique mix')
    ax[1,0].axvline(BLEND,color='#a26b34',ls=':',lw=1.7);ax[1,0].set_xlabel('RF mixture weight λ');ax[1,0].set_ylabel('Distribution distance (lower is better)')
    ax[1,0].set_ylim(bottom=0);ax[1,0].legend(frameon=False,fontsize=9);ax[1,0].set_title('C  Exploratory mixture sensitivity',loc='left')
    h=pd.DataFrame(d['length_counts'])
    for k,name in enumerate(['Held-out real','Markov','Hybrid']):
        sub=h[h.source==name].sort_values('strokes');ax[1,1].step(sub.strokes,sub['count'].cumsum()/sub['count'].sum(),where='post',label=name,color=c[k],lw=2)
    ax[1,1].set_xlim(0,max(35,int(h.strokes.max())));ax[1,1].set_ylim(0,1.02);ax[1,1].set_xlabel('Strokes per rally');ax[1,1].set_ylabel('Empirical cumulative probability')
    ax[1,1].legend(frameon=False,fontsize=9);ax[1,1].set_title('D  Rally-length distribution check',loc='left')
    for a in ax.flat:a.grid(axis='y',alpha=.17)
    fig.suptitle('ShuttleLab V2 | Model robustness and simulation validation',fontsize=15,fontweight='bold')
    fig.savefig(OUT/'stage2_model_and_validation.png',dpi=220,facecolor='white');fig.savefig(OUT/'stage2_model_and_validation.pdf',facecolor='white');plt.close(fig)
    fig,ax=plt.subplots(1,2,figsize=(12.4,4.9),layout='constrained')
    a=pd.DataFrame(d['attack_repeats']);s=a.groupby('attack_weight').p1_win.agg(['mean','std']).reset_index()
    ax[0].plot(s.attack_weight,s['mean']*100,'o-',lw=2.5,color=c[0]);ax[0].fill_between(s.attack_weight,(s['mean']-s['std'])*100,(s['mean']+s['std'])*100,alpha=.18,color=c[0])
    ax[0].axhline(50,ls='--',color='#82939e');ax[0].axvline(1,ls=':',color='#82939e');ax[0].set_xlabel('ATTACK action multiplier');ax[0].set_ylabel('P1 simulated rally win (%)');ax[0].set_title('A  Attack-weight sensitivity (mean ± SD)',loc='left')
    rr=pd.DataFrame(d['strategy_repeats']);strategies=['Balanced','Attack','Control']
    for i,name in enumerate(strategies):
        z=rr[rr.strategy==name].sort_values('seed').p1_win.values*100
        ax[1].bar(i,z.mean(),color=c[i],alpha=.85,width=.62);ax[1].scatter([i+v for v in [-.15,-.075,0,.075,.15]],z,s=27,color='#233b49',zorder=4)
        ax[1].text(i,z.max()+1.5,f'{z.mean():.1f}%',ha='center',fontweight='bold',fontsize=10)
    ax[1].set_xticks(range(3),strategies);ax[1].axhline(50,color='#82939e',ls='--');ax[1].set_ylim(0,70);ax[1].set_ylabel('P1 simulated rally win (%)');ax[1].set_title('B  Five fixed Monte Carlo seeds',loc='left')
    for a in ax:a.grid(axis='y',alpha=.15)
    fig.suptitle('ShuttleLab V2 | Model-conditional tactical scenarios',fontsize=15,fontweight='bold')
    fig.savefig(OUT/'stage2_tactical_sensitivity.png',dpi=220,facecolor='white');fig.savefig(OUT/'stage2_tactical_sensitivity.pdf',facecolor='white');plt.close(fig)

if __name__=='__main__':main()
