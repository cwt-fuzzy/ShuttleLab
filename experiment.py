# -*- coding: utf-8 -*-
"""ShuttleLab V1: match-disjoint stroke prediction + stochastic tactical simulation."""
from pathlib import Path
from collections import Counter, defaultdict
import csv, json, random, math
import numpy as np
import pandas as pd
from sklearn.model_selection import GroupShuffleSplit
from sklearn.feature_extraction import DictVectorizer
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import accuracy_score, f1_score, confusion_matrix
from sklearn.dummy import DummyClassifier

ROOT=Path(__file__).resolve().parent
OUT=ROOT/'results'
OUT.mkdir(exist_ok=True)
SEED=2026
CATS=['SERVE','NET','LIFT','CLEAR','ATTACK','DROP','DRIVE','OTHER']
CN={'SERVE':'发球','NET':'网前','LIFT':'挑球','CLEAR':'高远球','ATTACK':'进攻','DROP':'吊球','DRIVE':'平抽推球','OTHER':'其他'}
MAP={}
for cat,names in {
 'SERVE':['發短球','發長球'], 'NET':['放小球','擋小球','勾球'],
 'LIFT':['挑球','防守回挑'], 'CLEAR':['長球'], 'ATTACK':['殺球','點扣','撲球'],
 'DROP':['切球','過度切球','過渡切球'], 'DRIVE':['平球','推球','小平球','後場抽平球','防守回抽']
}.items():
 for name in names: MAP[name]=cat
END=['HIT_WIN','RECV_WIN']
STYLES={'balanced':{},'attack':{'ATTACK':2.0,'DRIVE':1.3,'LIFT':0.75},'control':{'NET':1.6,'DROP':1.6,'CLEAR':1.3,'ATTACK':0.75}}
STYLE_CN={'balanced':'均衡','attack':'进攻','control':'控制'}

def load():
 files=sorted((ROOT/'data'/'raw').rglob('set*.csv'))
 if not files: raise SystemExit('未找到比赛数据 data/raw。')
 d=pd.concat([pd.read_csv(p).assign(match=p.parent.name, set_id=p.stem) for p in files],ignore_index=True)
 d=d.sort_values(['match','set_id','rally','ball_round']).reset_index(drop=True)
 d['stroke']=d.type.map(MAP).fillna('OTHER')
 d['zone']=pd.to_numeric(d.landing_area,errors='coerce').fillna(0).astype(int).clip(0,16)
 rallies=[]
 for (match,set_id,ri),g in d.groupby(['match','set_id','rally'],sort=False):
  a=g.to_dict('records'); winner=a[-1]['getpoint_player']
  if winner not in ['A','B']: continue
  if any(x['player'] not in ['A','B'] for x in a): continue
  if [int(x['ball_round']) for x in a]!=list(range(1,len(a)+1)):continue
  if any(a[j]['player']==a[j-1]['player'] for j in range(1,len(a))):continue
  rallies.append({'match':match,'set':set_id,'rally':int(ri),'shots':a,'winner':winner})
 return d,rallies,files

def phase(n): return '1' if n==1 else '2-3' if n<=3 else '4-7' if n<=7 else '8+'
def feats(prev,cur,n,zone):return {'prev2':prev,'prev1':cur,'phase':phase(n),'zone':str(zone)}
def key(prev,cur,n):return '|'.join((prev,cur,phase(n)))
def rfkey(prev,cur,n,zone):return key(prev,cur,n)+'|'+str(zone)

def get_samples(rallies):
 X=[];y=[]
 for r in rallies:
  a=r['shots']
  for i in range(len(a)-1):
   prev=a[i-1]['stroke'] if i else 'START'
   X.append(feats(prev,a[i]['stroke'],i+1,a[i]['zone']))
   y.append(a[i+1]['stroke'])
 return X,y

def table_fit(rallies):
 t1=defaultdict(Counter);t2=defaultdict(Counter);global_c=Counter();starts=Counter();zones=defaultdict(Counter)
 for r in rallies:
  a=r['shots']; starts[a[0]['stroke']]+=1
  for i,s in enumerate(a):
   cur=s['stroke'];prev=a[i-1]['stroke'] if i else 'START'
   target=a[i+1]['stroke'] if i+1<len(a) else ('HIT_WIN' if r['winner']==s['player'] else 'RECV_WIN')
   t1[cur][target]+=1;t2[key(prev,cur,i+1)][target]+=1;global_c[target]+=1
   zones[cur][str(s['zone'])]+=1
 return {'first':dict(t1),'second':dict(t2),'global':global_c,'starts':starts,'zones':dict(zones)}

def counts(tab,prev,cur,n,order=2):
 c=tab['second'].get(key(prev,cur,n),{}) if order==2 else {}
 if sum(c.values())<8:c=tab['first'].get(cur,{})
 return c if c else tab['global']

def predict_markov(tab,X,order):
 res=[]
 for x in X:
  n={'1':1,'2-3':2,'4-7':4,'8+':8}[x['phase']]
  c=counts(tab,x['prev2'],x['prev1'],n,order)
  res.append(max(CATS,key=lambda a:c.get(a,0)))
 return res

def metrics(name,y,pred):
 return {'model':name,'accuracy':float(accuracy_score(y,pred)),'macro_f1':float(f1_score(y,pred,labels=CATS,average='macro',zero_division=0))}

def pick(rng,c):
 keys=list(c); weights=list(c.values())
 return rng.choices(keys,weights=weights,k=1)[0]

def sim_rally(tab,rf,rng,style='balanced',server=0,blend=.35):
 cur=pick(rng,tab['starts']);prev='START';hitter=server
 zone=int(pick(rng,tab['zones'][cur])); path=[]
 for n in range(1,151):
  path.append({'stroke':cur,'zone':zone,'hitter':hitter})
  c=counts(tab,prev,cur,n)
  terminal={a:c.get(a,0) for a in END};cont={a:c.get(a,0) for a in CATS}
  total=sum(c.values());cont_n=sum(cont.values())
  event=pick(rng,{'continue':cont_n,**terminal})
  if event!='continue':return (hitter if event=='HIT_WIN' else 1-hitter),path
  probs=rf.get(rfkey(prev,cur,n,zone),{})
  merged={a:((1-blend)*cont[a]/cont_n+blend*probs.get(a,0)) if cont[a]>0 else 0 for a in CATS}
  if hitter==1: # next hitter is player 1 (index 0)
   merged={a:v*STYLES[style].get(a,1.0) for a,v in merged.items()}
  if not sum(merged.values()):merged=cont
  prev,cur=cur,pick(rng,merged);zone=int(pick(rng,tab['zones'][cur]));hitter=1-hitter
 # no invented winner: caller retries unresolved rally
 return None,path

def resolved(tab,rf,rng,style,server,blend=.35):
 for _ in range(100):
  win,path=sim_rally(tab,rf,rng,style,server,blend)
  if win is not None:return win,path
 raise RuntimeError('仿真未能收敛至回合终止状态')

def evaluation(tab,rf,test):
 rng=random.Random(SEED+8);vals={}
 truth_len=[len(r['shots']) for r in test]
 truth_sw=np.mean([r['winner']==r['shots'][0]['player'] for r in test])
 for b in [0,.35]:
  res=[resolved(tab,rf,rng,'balanced',0,b) for _ in range(1200)]
  vals['Markov' if b==0 else 'Hybrid']={'mean_length':float(np.mean([len(x[1]) for x in res])),'server_win':float(np.mean([x[0]==0 for x in res]))}
 vals['Held-out real']={'mean_length':float(np.mean(truth_len)),'server_win':float(truth_sw)}
 return vals

def scenario(tab,rf,style,seed):
 rng=random.Random(seed);rallies=[];p=0;total_l=0;count=3600; dist=Counter();replays=[]
 for i in range(count):
  w,path=resolved(tab,rf,rng,style,i%2)
  p+=(w==0);total_l+=len(path);dist.update(x['stroke'] for x in path if x['hitter']==0)
  if i<12:replays.append({'winner':w,'shots':path})
 n_games=240;wins=0
 for i in range(n_games):
  score=[0,0];server=i%2
  while max(score)<30 and not(max(score)>=21 and abs(score[0]-score[1])>=2):
   w,_=resolved(tab,rf,rng,style,server)
   score[w]+=1;server=w
  wins+=score[0]>score[1]
 prob=p/count;ci=1.96*math.sqrt(prob*(1-prob)/count)
 return {'style':style,'name':STYLE_CN[style],'rallies':count,'p1_rally_win':prob,'ci95':[max(0,prob-ci),min(1,prob+ci)],'mean_length':total_l/count,'games':n_games,'p1_game_win':wins/n_games,'shot_distribution':dict(dist),'replays':replays}

def run():
 d,r,files=load();groups=[x['match'] for x in r]
 train_i,test_i=next(GroupShuffleSplit(n_splits=1,test_size=.27,random_state=SEED).split(r,groups=groups))
 train=[r[i] for i in train_i];test=[r[i] for i in test_i]
 assert not set(x['match'] for x in train)&set(x['match'] for x in test)
 X,y=get_samples(train);Xt,yt=get_samples(test)
 v=DictVectorizer();x=v.fit_transform(X);xt=v.transform(Xt)
 model=RandomForestClassifier(n_estimators=160,min_samples_leaf=4,class_weight='balanced_subsample',random_state=SEED,n_jobs=-1)
 model.fit(x,y)
 tab=table_fit(train)
 pred=model.predict(xt);base=DummyClassifier(strategy='most_frequent').fit(x,y)
 scores=[metrics('Frequency',yt,base.predict(xt)),metrics('Markov-1',yt,predict_markov(tab,Xt,1)),metrics('Markov-2',yt,predict_markov(tab,Xt,2)),metrics('Random Forest',yt,pred)]
 # Precompute the RF distribution; browser can run inference/simulation offline.
 inputs=[];keys=[]
 for p in ['START']+CATS:
  for c in CATS:
   for n in [1,2,4,8]:
    for z in range(17):
     inputs.append(feats(p,c,n,z));keys.append(rfkey(p,c,n,z))
 ps=model.predict_proba(v.transform(inputs))
 rf={k:{a:round(float(q),7) for a,q in zip(model.classes_,row)} for k,row in zip(keys,ps)}
 importance=Counter()
 for n,val in zip(v.get_feature_names_out(),model.feature_importances_):
  importance[n.split('=')[0]]+=float(val)
 print('数据:',len(d),'条;',len(r),'完整回合。训练/测试:',len(train),len(test))
 print('模型:',scores,flush=True)
 evals=evaluation(tab,rf,test)
 scenarios=[]
 for i,s in enumerate(STYLES):
  print('模拟战术:',STYLE_CN[s],flush=True);scenarios.append(scenario(tab,rf,s,SEED+100+i))
 result={'seed':SEED,'data':{'files':len(files),'matches':int(d.match.nunique()),'raw_strokes':len(d),'raw_rallies':int(d.groupby(['match','set_id','rally']).ngroups),'valid_rallies':len(r),'valid_strokes':sum(len(x['shots']) for x in r),'train_matches':sorted({x['match'] for x in train}),'test_matches':sorted({x['match'] for x in test}),'train_rallies':len(train),'test_rallies':len(test),'train_samples':len(y),'test_samples':len(yt),'classes':CATS,'shot_counts':dict(Counter(d.stroke)),'zone_counts':{str(k):int(v) for k,v in d.zone.value_counts().items()}},
 'metrics':scores,'confusion':confusion_matrix(yt,pred,labels=CATS).tolist(),'feature_importance':dict(importance),'validation':evals,'scenarios':scenarios,
 'markov':tab,'rf':rf,'styles':STYLES,'labels':CN}
 with (OUT/'results.json').open('w',encoding='utf-8') as f:json.dump(result,f,ensure_ascii=False,separators=(',',':'))
 pd.DataFrame(scores).to_csv(OUT/'model_metrics.csv',index=False)
 pd.DataFrame([{k:v for k,v in s.items() if k not in ('replays','shot_distribution','ci95')} for s in scenarios]).to_csv(OUT/'scenario_metrics.csv',index=False)
 pd.DataFrame(result['confusion'],index=CATS,columns=CATS).to_csv(OUT/'confusion_matrix.csv')
 print('实验结果已导出。',flush=True)
 make_charts(result)
 render_dashboard(result)

def make_charts(r):
 import matplotlib
 matplotlib.use('Agg')
 import matplotlib.pyplot as plt
 plt.rcParams.update({'font.size':11,'axes.spines.top':False,'axes.spines.right':False,'figure.dpi':150})
 fig,ax=plt.subplots(2,2,figsize=(12,8),constrained_layout=True)
 vals=r['metrics']; x=np.arange(len(vals))
 ax[0,0].bar(x-.18,[v['accuracy'] for v in vals],.36,label='Accuracy',color='#2779a7')
 ax[0,0].bar(x+.18,[v['macro_f1'] for v in vals],.36,label='Macro-F1',color='#e79b41')
 ax[0,0].set_xticks(x,[v['model'] for v in vals],rotation=14);ax[0,0].set_ylim(0,1);ax[0,0].legend();ax[0,0].set_title('A  Held-out match prediction')
 cm=np.array(r['confusion']);im=ax[0,1].imshow(cm,cmap='Blues');ax[0,1].set_xticks(range(8),CATS,rotation=45,ha='right');ax[0,1].set_yticks(range(8),CATS);ax[0,1].set_xlabel('Predicted');ax[0,1].set_ylabel('Actual');ax[0,1].set_title('B  Random forest confusion matrix');fig.colorbar(im,ax=ax[0,1],shrink=.7)
 for i in range(8):
  for j in range(8):ax[0,1].text(j,i,cm[i,j],ha='center',va='center',fontsize=8,color='white' if cm[i,j]>.55*cm.max() else '#172c40')
 ss=r['scenarios'];p=[s['p1_rally_win'] for s in ss];err=[s['ci95'][1]-s['p1_rally_win'] for s in ss];xp=np.arange(3)
 ax[1,0].bar(xp,p,yerr=err,capsize=5,color=['#7da6bc','#de8942','#34a58a']);ax[1,0].axhline(.5,color='#666',ls='--');ax[1,0].set_xticks(xp,[s['style'] for s in ss]);ax[1,0].set_ylim(0,1);ax[1,0].set_title('C  Simulated P1 rally win probability');ax[1,0].set_ylabel('Probability (MC 95% CI)')
 va=r['validation']; names=list(va); ax[1,1].bar(names,[va[k]['mean_length'] for k in names],color=['#7da6bc','#34a58a','#334155']);ax[1,1].set_ylabel('Strokes per rally');ax[1,1].set_title('D  Rally length validation'); 
 fig.savefig(OUT/'experiment_overview.png',dpi=220);fig.savefig(OUT/'experiment_overview.pdf');plt.close(fig)

def render_dashboard(r):
 tpl=(ROOT/'dashboard_template.html').read_text(encoding='utf-8')
 # Script-safe JSON (replace opening angle brackets); offline single-file.
 payload=json.dumps(r,ensure_ascii=False,separators=(',',':')).replace('<','\\u003c')
 (ROOT/'ShuttleLab.html').write_text(tpl.replace('__RESULTS_JSON__',payload),encoding='utf-8')

if __name__=='__main__':run()
