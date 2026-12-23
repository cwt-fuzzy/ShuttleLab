# -*- coding: utf-8 -*-
"""Phase 1: compare leakage-safe next-shot predictors on the existing match split."""
from pathlib import Path
from collections import Counter, defaultdict
import json, time, math, warnings
import numpy as np
import pandas as pd
import joblib
from sklearn.model_selection import GroupShuffleSplit, GroupKFold
from sklearn.feature_extraction import DictVectorizer
from sklearn.ensemble import RandomForestClassifier, ExtraTreesClassifier, HistGradientBoostingClassifier
from sklearn.metrics import accuracy_score, f1_score, confusion_matrix, log_loss, classification_report
from sklearn.pipeline import Pipeline
from threadpoolctl import threadpool_limits
from experiment import load, phase, feats, SEED

ROOT=Path(__file__).resolve().parent
OUT=ROOT/'results_v2'
OUT.mkdir(exist_ok=True)
LABELS=['NET','LIFT','CLEAR','ATTACK','DROP','DRIVE']
CN={'NET':'网前球','LIFT':'挑球','CLEAR':'高远球','ATTACK':'进攻球','DROP':'吊球','DRIVE':'平抽推球'}
IDX={v:i for i,v in enumerate(LABELS)}

def value(s, field):
    v=s.get(field)
    if pd.isna(v):return 'MISSING'
    try:
        return str(int(v))
    except (ValueError,TypeError):
        return str(v)

def make_samples(rallies):
    rows=[]
    skipped=Counter()
    for r in rallies:
        a=r['shots']
        for i in range(len(a)-1):
            cur=a[i]
            y=a[i+1]['stroke']
            if y not in LABELS:
                skipped[y]+=1
                continue
            prev=a[i-1] if i else None
            old=a[i-2] if i>=2 else None
            # Only observations from shot <= i are known before the NEXT shot.
            base=feats(prev['stroke'] if prev else 'START',cur['stroke'],i+1,cur['zone'])
            more=dict(base)
            more.update({'prev3':old['stroke'] if old else 'START',
                         'prev_zone':str(prev['zone']) if prev else 'START',
                         'shot_subtype':str(cur['type']),
                         'prev_subtype':str(prev['type']) if prev else 'START',
                         'shot_count_log':math.log1p(i+1)})
            for col in ['hit_area','hit_height','landing_height','player_location_area',
                        'opponent_location_area','backhand','aroundhead']:
                more[col]=value(cur,col)
            rows.append({'base':base,'full':more,'target':y,'match':r['match'],'set':r['set'],
                         'rally':r['rally'],'current_ball':i+1})
    return rows,skipped

# Same 8/3 match split as V1. Candidate choice uses only grouped CV on its training side.
def split_rallies(rallies):
    g=[r['match'] for r in rallies]
    tr,te=next(GroupShuffleSplit(n_splits=1,test_size=.27,random_state=SEED).split(rallies,groups=g))
    train=[rallies[i] for i in tr];test=[rallies[i] for i in te]
    assert not {r['match'] for r in train}&{r['match'] for r in test}
    return train,test

def make_model(name):
    # Dense one-hot data is small (~7k rows × 150 fields) and compatible with all models.
    if name=='RF-basic':
        clf=RandomForestClassifier(n_estimators=160,min_samples_leaf=4,class_weight='balanced_subsample',n_jobs=-1,random_state=SEED)
    elif name=='RF-expanded-4':
        clf=RandomForestClassifier(n_estimators=180,min_samples_leaf=4,class_weight='balanced_subsample',n_jobs=-1,random_state=SEED)
    elif name=='RF-expanded-8':
        clf=RandomForestClassifier(n_estimators=180,min_samples_leaf=8,class_weight='balanced_subsample',n_jobs=-1,random_state=SEED)
    elif name=='ExtraTrees':
        clf=ExtraTreesClassifier(n_estimators=180,min_samples_leaf=4,class_weight='balanced',n_jobs=-1,random_state=SEED)
    elif name=='HistGB':
        clf=HistGradientBoostingClassifier(max_iter=120,max_leaf_nodes=23,learning_rate=.08,min_samples_leaf=25,
                                           l2_regularization=1.0,class_weight='balanced',random_state=SEED,early_stopping=False)
    else:raise ValueError(name)
    return Pipeline([('encode',DictVectorizer(sparse=False)),('classifier',clf)])

def x(rows, name):return [r['base' if name=='RF-basic' else 'full'] for r in rows]
def y(rows):return np.array([r['target'] for r in rows])

def aligned_prob(model, rows, name):
    p=np.zeros((len(rows),len(LABELS)))
    raw=model.predict_proba(x(rows,name))
    for j,l in enumerate(model.classes_):
        p[:,IDX[l]]=raw[:,j]
    return p

def report_scores(yt, p):
    pred=np.array(LABELS)[np.argmax(p,axis=1)]
    top2=np.argsort(-p,axis=1,kind='stable')[:,:2]
    hits=[IDX[v] in row for v,row in zip(yt,top2)]
    return {'accuracy':float(accuracy_score(yt,pred)), 'macro_f1':float(f1_score(yt,pred,labels=LABELS,average='macro',zero_division=0)),
            'top2_accuracy':float(np.mean(hits)),
            'log_loss':float(log_loss(yt,p[:,np.argsort(LABELS)],labels=sorted(LABELS)))}

def markov_probs(train,test,order):
    glob=Counter(r['target'] for r in train);a=defaultdict(Counter);b=defaultdict(Counter)
    for r in train:
        f=r['base'];t=r['target']
        a[f['prev1']][t]+=1
        b[(f['prev2'],f['prev1'],f['phase'])][t]+=1
    res=[]
    for r in test:
        f=r['base']
        c=b.get((f['prev2'],f['prev1'],f['phase']),{}) if order==2 else {}
        if sum(c.values())<8:c=a.get(f['prev1'],{}) if order else glob
        if not c:c=glob
        vals=np.array([c.get(v,0)+.5 for v in LABELS],dtype=float)
        res.append(vals/vals.sum())
    return np.array(res)

def main():
    start=time.time()
    d,rallies,files=load();tr,te=split_rallies(rallies);train,skip_train=make_samples(tr);test,skip_test=make_samples(te)
    yt=y(test);groups=np.array([r['match'] for r in train])
    print('训练/测试比赛：',len(set(groups)),len({r['match'] for r in test}),flush=True)
    print('有效六类样本：',len(train),len(test),'；排除未知目标：',dict(skip_train),dict(skip_test),flush=True)
    cv=GroupKFold(n_splits=4)
    names=['RF-basic','RF-expanded-4','RF-expanded-8','ExtraTrees','HistGB']
    cv_results=[]
    for name in names:
        print('分组交叉验证：',name,flush=True)
        foldvals=[]
        for fold,(train_idx,val_idx) in enumerate(cv.split(train, y(train), groups=groups),1):
            aa=[train[i] for i in train_idx];bb=[train[i] for i in val_idx]
            assert not {q['match'] for q in aa}&{q['match'] for q in bb}
            with threadpool_limits(limits=2):
                model=make_model(name).fit(x(aa,name),y(aa))
                p=aligned_prob(model,bb,name)
            scores=report_scores(y(bb),p)
            foldvals.append(scores)
            print('  fold',fold,'macro-F1',round(scores['macro_f1'],4),flush=True)
        rec={'model':name,'folds':foldvals}
        for k in foldvals[0]:
            rec[k+'_mean']=float(np.mean([m[k] for m in foldvals]))
            rec[k+'_std']=float(np.std([m[k] for m in foldvals],ddof=1))
        cv_results.append(rec)
    # Select among all candidates, including the baseline. Tie-break by mean accuracy, never held-out metrics.
    selected=max(cv_results,key=lambda t:(t['macro_f1_mean'],t['accuracy_mean']))['model']
    print('训练集交叉验证选中：',selected,flush=True)
    candidate_names=['RF-basic']+([selected] if selected!='RF-basic' else [])
    models={};preds={}
    for name in candidate_names:
        with threadpool_limits(limits=2):
            model=make_model(name).fit(x(train,name),y(train))
            p=aligned_prob(model,test,name)
        models[name]=model;preds[name]=p
    heldout=[{'model':n,**report_scores(yt,p)} for n,p in
             [('Frequency',markov_probs(train,test,0)),
              ('Markov-1',markov_probs(train,test,1)),
              ('Markov-2',markov_probs(train,test,2))]+list(preds.items())]
    chosen_p=preds[selected];chosen_pred=np.array(LABELS)[chosen_p.argmax(axis=1)]
    print('独立测试结果：',heldout,flush=True)
    by_match=[]
    for match in sorted({r['match'] for r in test}):
        mask=np.array([r['match']==match for r in test])
        by_match.append({'match':match,'samples':int(mask.sum()),**report_scores(yt[mask],chosen_p[mask])})
    cm=confusion_matrix(yt,chosen_pred,labels=LABELS)
    perclass=classification_report(yt,chosen_pred,labels=LABELS,output_dict=True,zero_division=0)
    # Store reproducible real predictions for future error analysis, not just aggregate bars.
    pp=[]
    for j,row in enumerate(test):
        rec={k:row[k] for k in ['match','set','rally','current_ball','target']}
        rec['prediction']=chosen_pred[j]
        for k,l in enumerate(LABELS):rec['prob_'+l]=float(chosen_p[j,k])
        pp.append(rec)
    pd.DataFrame(pp).to_csv(OUT/'heldout_predictions.csv',index=False,encoding='utf-8-sig')
    pd.DataFrame([{k:v for k,v in z.items() if k!='folds'} for z in cv_results]).to_csv(OUT/'cv_results.csv',index=False)
    pd.DataFrame([{'model':z['model'],'fold':i+1,**s} for z in cv_results for i,s in enumerate(z['folds'])]).to_csv(OUT/'cv_folds.csv',index=False)
    pd.DataFrame(heldout).to_csv(OUT/'heldout_metrics.csv',index=False)
    pd.DataFrame(cm,index=LABELS,columns=LABELS).to_csv(OUT/'confusion_matrix.csv')
    pd.DataFrame(by_match).to_csv(OUT/'by_match_metrics.csv',index=False,encoding='utf-8-sig')
    pd.DataFrame([{'class':l,**perclass[l]} for l in LABELS]).to_csv(OUT/'per_class_metrics.csv',index=False)
    # Artifact generated locally by this program, reload only from trusted project source.
    joblib.dump({'model':models[selected],'feature_mode':'base' if selected=='RF-basic' else 'full','labels':LABELS,'name':selected},OUT/'predictor_v2.joblib',compress=3)
    info={'train_matches':sorted({r['match'] for r in tr}),'test_matches':sorted({r['match'] for r in te}),
          'train_rallies':len(tr),'test_rallies':len(te),'train_samples':len(train),'test_samples':len(test),
          'excluded_train_targets':dict(skip_train),'excluded_test_targets':dict(skip_test),
          'opening_counts':dict(Counter(r['shots'][0]['stroke'] for r in rallies)),
          'train_class_counts':dict(Counter(y(train))),'test_class_counts':dict(Counter(yt)),
          'labels':LABELS,'selected':selected,'cv':cv_results,'heldout':heldout,'by_match':by_match,
          'confusion':cm.tolist(),'perclass':perclass,'seconds':round(time.time()-start,2)}
    (OUT/'phase1_results.json').write_text(json.dumps(info,ensure_ascii=False,indent=2),encoding='utf-8')
    draw(info)
    print('V2 第一阶段完成：',OUT,flush=True)

def draw(r):
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    plt.rcParams.update({'font.family':'DejaVu Sans','font.size':11,'axes.spines.top':False,'axes.spines.right':False,'axes.titleweight':'bold',
                         'axes.labelcolor':'#1f3344','text.color':'#1f3344','axes.edgecolor':'#b9ccd4','xtick.color':'#3e5665','ytick.color':'#3e5665'})
    fig,ax=plt.subplots(2,2,figsize=(13.7,9.5),layout='constrained')
    palette=['#91afbf','#589ab9','#387dac','#40a18a','#d48b45']
    cv=r['cv'];xx=np.arange(len(cv));vals=[z['macro_f1_mean'] for z in cv]
    cols=['#40a18a' if z['model']==r['selected'] else '#9fb9c8' for z in cv]
    ax[0,0].bar(xx,vals,yerr=[z['macro_f1_std'] for z in cv],capsize=4,color=cols)
    ax[0,0].set_xticks(xx,[z['model'].replace('expanded','exp.') for z in cv],rotation=18,ha='right')
    ax[0,0].set_ylim(0,.85);ax[0,0].set_ylabel('Macro-F1');ax[0,0].set_title('A  Training-only grouped CV (mean ± SD)',loc='left');ax[0,0].grid(axis='y',alpha=.18)
    for j,v in enumerate(vals):ax[0,0].text(j,v+.045,f'{v:.3f}',ha='center',fontsize=9)
    hs=r['heldout'];xx=np.arange(len(hs));w=.23
    for k,(metric,label,col) in enumerate([('accuracy','Accuracy','#3188b4'),('macro_f1','Macro-F1','#e7a54e'),('top2_accuracy','Top-2','#40a18a')]):
        ax[0,1].bar(xx+(k-1)*w,[z[metric] for z in hs],w,label=label,color=col)
    ax[0,1].set_xticks(xx,[z['model'].replace('expanded','exp.') for z in hs],rotation=16,ha='right');ax[0,1].set_ylim(0,1)
    ax[0,1].legend(frameon=False,ncol=3,fontsize=9);ax[0,1].set_title('B  Held-out match evaluation',loc='left');ax[0,1].grid(axis='y',alpha=.18)
    cm=np.array(r['confusion']);rn=cm/np.maximum(1,cm.sum(axis=1,keepdims=True));im=ax[1,0].imshow(rn,vmin=0,vmax=1,cmap='Blues')
    ax[1,0].set_xticks(range(6),LABELS,rotation=30,ha='right');ax[1,0].set_yticks(range(6),LABELS)
    for i in range(6):
        for j in range(6):ax[1,0].text(j,i,f'{rn[i,j]:.0%}\n({cm[i,j]})',ha='center',va='center',fontsize=9,color='white' if rn[i,j]>.52 else '#203c4b')
    ax[1,0].set_xlabel('Predicted');ax[1,0].set_ylabel('Actual');ax[1,0].set_title('C  Confusion matrix (row-normalized)',loc='left')
    fig.colorbar(im,ax=ax[1,0],shrink=.82,label='Row fraction')
    xx=np.arange(6);vals=[r['perclass'][l]['f1-score'] for l in LABELS]
    ax[1,1].bar(xx,vals,color=['#3a9e95','#50a1b5','#6d9ecc','#d79552','#71ac87','#8b9bb4']);ax[1,1].set_xticks(xx,LABELS,rotation=25,ha='right')
    ax[1,1].set_ylabel('F1');ax[1,1].set_ylim(0,1);ax[1,1].set_title('D  Technique-level F1 scores',loc='left');ax[1,1].grid(axis='y',alpha=.18)
    for j,v in enumerate(vals):ax[1,1].text(j,v+.025,f'{v:.2f}',ha='center')
    fig.suptitle('ShuttleLab V2 · Stage 1 | Next-stroke prediction',fontsize=17,fontweight='bold')
    fig.savefig(OUT/'stage1_model_evaluation.png',dpi=230,facecolor='white')
    fig.savefig(OUT/'stage1_model_evaluation.pdf',facecolor='white');plt.close(fig)

if __name__=='__main__':main()
