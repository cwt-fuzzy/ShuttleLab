'use strict';
const $=id=>document.getElementById(id);
const OP={Balanced:'均衡型',Attack:'进攻型',Control:'控制型'};
const PO={Markov:'马尔可夫',Balanced:'固定均衡',Attack:'固定进攻',Control:'固定控制',Adaptive:'AI 动态决策'};
const TECH={START:'起始',SERVE:'发球',NET:'网前',LIFT:'挑球',CLEAR:'高远球',ATTACK:'进攻球',DROP:'吊球',DRIVE:'平抽挡'};
const CAND=n=>PO[n]||((TECH[n?.replace(' focus','')]||n)+'偏重');
const COL={Markov:'#809dad',Balanced:'#549cc8',Attack:'#e9ab57',Control:'#79a78d',Adaptive:'#52d6b9'};
const STATUS={queued:'排队中',running:'计算中',cancelling:'正在停止',cancelled:'已停止',completed:'实验完成',failed:'实验失败'};
const QUAL={supported:'有统计支持',uncertain:'优势尚不确定',insufficient:'样本不足',provisional:'暂定排名',single:'单策略',empty:'等待配对'};
const ACTIVE=new Set(['queued','running','cancelling']);
const pct=x=>x==null?'—':(x*100).toFixed(1)+'%';
const pp=x=>x==null?'—':(x>0?'+':'')+(x*100).toFixed(1);
const fix=(x,d=2)=>x==null?'—':Number(x).toFixed(d);
const n=x=>x==null?'—':Number(x).toLocaleString('en-US');
const ci=x=>x?.[0]==null?'—':pct(x[0])+'–'+pct(x[1]);
const ppci=x=>x?.[0]==null?'—':'['+pp(x[0])+', '+pp(x[1])+']';
const sec=x=>x==null?'—':x<60?x.toFixed(1)+' s':Math.floor(x/60)+'m '+Math.floor(x%60)+'s';
const pval=x=>x==null?'—':x<.001?'<0.001':x.toFixed(3);
const esc=s=>String(s??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
let conf=null,rec=null,recOpp='Balanced',sens=null,sensJob=null,sensToken=0,sensBusy=false,exp=null,expToken=0;
function error(id,msg){$(id).textContent=msg||'';$(id).hidden=!msg;}
async function api(path,opts){const r=await fetch(path,opts);let v;try{v=await r.json();}catch(_){throw Error('接口返回异常 ('+r.status+')');}if(!r.ok){let e=Error(v.error||'HTTP '+r.status);e.status=r.status;e.reply=v;throw e;}return v;}
const post=body=>({method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)});
function tab(id){if(!['recommend','sensitivity','explanation'].includes(id))id='recommend';for(let b of document.querySelectorAll('[data-tab]'))b.setAttribute('aria-selected',b.dataset.tab===id);for(let el of document.querySelectorAll('.tabpage'))el.hidden=el.id!==id;if(location.hash!=='#'+id)history.replaceState(null,'','#'+id);if(id==='explanation'&&!exp&&conf)runExplain(null);}
document.querySelectorAll('[data-tab]').forEach(b=>b.onclick=()=>tab(b.dataset.tab));
function download(obj,name){const u=URL.createObjectURL(new Blob([JSON.stringify(obj,null,2)],{type:'application/json;charset=utf-8'}));const a=document.createElement('a');a.href=u;a.download=name;a.click();setTimeout(()=>URL.revokeObjectURL(u),1000);}
document.querySelectorAll('[data-svg]').forEach(b=>b.onclick=()=>{let v=$(b.dataset.svg).querySelector('svg');if(!v)return;const u=URL.createObjectURL(new Blob([new XMLSerializer().serializeToString(v)],{type:'image/svg+xml;charset=utf-8'}));let a=document.createElement('a');a.href=u;a.download='ShuttleLab_'+b.dataset.svg+'.svg';a.click();setTimeout(()=>URL.revokeObjectURL(u),1000);});
const cgrid='#344b5e',ctext='#a9c2d1',cwhite='#e3f2f5';
function txt(x,y,t,extra=''){return '<text x="'+x+'" y="'+y+'" fill="'+ctext+'" font-size="11" '+extra+'>'+esc(t)+'</text>'}
function ln(x,y,x2,y2,col=cgrid,extra=''){return '<line x1="'+x+'" y1="'+y+'" x2="'+x2+'" y2="'+y2+'" stroke="'+col+'" '+extra+'/>'}
function rect(x,y,w,h,c){return '<rect x="'+x+'" y="'+y+'" width="'+Math.max(0,w)+'" height="'+Math.max(0,h)+'" rx="3" fill="'+c+'"/>'}
function dot(x,y,c='#fff',r=4){return '<circle cx="'+x+'" cy="'+y+'" r="'+r+'" fill="'+c+'"/>'}
function whisk(x0,x1,y){return ln(x0,y,x1,y,cwhite,'stroke-width="1.4"')+ln(x0,y-4,x0,y+4,cwhite)+ln(x1,y-4,x1,y+4,cwhite);}
function whiskV(x,y0,y1,col){return ln(x,y0,x,y1,col,'stroke-width="1.4"')+ln(x-4,y0,x+4,y0,col)+ln(x-4,y1,x+4,y1,col);}
function svg(id,body,title,w=480,h=250){$(id).innerHTML='<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 '+w+' '+h+'" role="img" aria-label="'+esc(title)+'" font-family="Arial, Microsoft YaHei, sans-serif"><title>'+esc(title)+'</title><rect width="'+w+'" height="'+h+'" rx="7" fill="#121f2e"/>'+body+'</svg>'}
function empty(id,msg='等待有效实验数据'){$(id).innerHTML='<div class="empty">'+esc(msg)+'</div>';}
function hbars(id,rows,title,label,options={}){if(!rows.some(x=>x.v!=null)){empty(id);return;}
 const W=480,H=options.h||Math.max(205,rows.length*33+38),L=104,R=412,T=13,B=H-26,X=x=>L+(R-L)*x;
 let html='';for(let i=0;i<=4;i++){let x=X(i/4);html+=ln(x,T,x,B)+txt(x,B+18,(i*25)+'%','text-anchor="middle"');}
 let step=(B-T)/rows.length;
 rows.forEach((r,i)=>{let y=T+step*(i+.5);html+=txt(L-8,y+4,r.label,'text-anchor="end"');if(r.v==null)return;
 let cl=r.color||'#52d6b9';let attr=r.branch?' class="pred-branch" tabindex="0" role="button" data-branch="'+esc(r.branch)+'"':'';
 html+='<g'+attr+'>'+(r.branch?'<rect x="'+(L-95)+'" y="'+(y-step/2+1)+'" width="'+(W-L+91)+'" height="'+(step-2)+'" fill="transparent" pointer-events="all"/>':'')+'<title>'+esc(r.label+' '+pct(r.v)+(r.ci?' · '+ci(r.ci):'')+(r.tip?' · '+r.tip:''))+'</title>'+rect(L,y-8,X(r.v)-L,16,cl)+(r.ci?.[0]==null?'':whisk(X(r.ci[0]),X(r.ci[1]),y))+(r.audit==null?'':dot(X(r.audit),y,'#ffdc88',3))+txt(473,y+4,pct(r.v),'font-weight="bold" text-anchor="end"')+'</g>';});
 svg(id,html,title,W,H);
}
function pointChart(id,series,cats,title,opts={}){if(!series.some(s=>s.values.some(v=>v?.y!=null))){empty(id);return;}
 let L=47,R=452,T=27,B=195,W=480,H=239,min=opts.min??0,max=opts.max??1;
 let X=i=>L+(R-L)*(cats.length===1?.5:i/(cats.length-1)),Y=y=>B-(B-T)*(Math.min(max,Math.max(min,y))-min)/(max-min);
 let body='';for(let k=0;k<=4;k++){let v=min+(max-min)*k/4;body+=ln(L,Y(v),R,Y(v))+txt(L-6,Y(v)+4,opts.axis?opts.axis(v):Math.round(v*100)+'%','text-anchor="end"');}
 if(min<0&&max>0)body+=ln(L,Y(0),R,Y(0),'#9eb6c4','stroke-dasharray="4 4"');
 cats.forEach((c,i)=>body+=txt(X(i),B+19,c,'text-anchor="middle"'));
 series.forEach((s,k)=>{let pts=s.values;let prev=null;pts.forEach((v,i)=>{if(v?.y==null){prev=null;return;}let x=X(i)+(series.length>1?(k-(series.length-1)/2)*8:0),y=Y(v.y);
 if(prev)body+=ln(prev[0],prev[1],x,y,s.color,'stroke-width="2"');prev=[x,y];
 body+='<g><title>'+esc(s.name+' · '+cats[i]+' · '+(opts.fmt?opts.fmt(v.y):pct(v.y))+(v.ci?.[0]!=null?' · '+(opts.cifmt?opts.cifmt(v.ci):ci(v.ci)):'')+(v.n!=null?' · n='+v.n:''))+'</title>'+(v.ci?.[0]!=null?whiskV(x,Y(v.ci[0]),Y(v.ci[1]),s.color):'')+dot(x,y,s.color,4.2)+'</g>';
 });let x=52+k*148;body+=ln(x,12,x+15,12,s.color,'stroke-width="3"')+txt(x+19,16,s.name,'font-size="10"');});
 svg(id,body,title,W,H);
}
let recSeq=0;
async function loadRec(){const t=++recSeq;const source=$('recSource').value;rec=null;$('deployGo').disabled=true;error('globalError','');try{let v=await api('/api/advisor/recommendation/'+encodeURIComponent(source));if(t!==recSeq)return;rec=v;if(!v.result.some(x=>x.opponent===recOpp))recOpp=v.result[0]?.opponent;renderRec();}catch(e){if(t===recSeq)error('globalError',e.message);}}
function renderRec(){if(!rec)return;let c=rec.config;$('recConfig').textContent=c.opponents.length*c.policies.length+'组 × '+c.games+'局 · MC '+c.budget+' / 后继状态 · Seed '+c.seed+' · '+(STATUS[rec.source_status]||rec.source_status);let cards=rec.result.map(r=>{
 let g=r.ranked[0];return '<button class="rec-card '+(r.opponent===recOpp?'active':'')+'" data-opp="'+r.opponent+'" aria-pressed="'+(r.opponent===recOpp)+'"><div class="top"><b>'+OP[r.opponent]+'</b><span class="quality '+(r.quality==='supported'?'good':'')+'">'+QUAL[r.quality]+'</span></div><strong>'+(r.leader?PO[r.leader]:'暂无领先者')+'</strong><div class="stat"><b>'+pct(g?.win_rate)+'</b> <span>样本领先策略 · n='+n(r.common_n)+'</span></div><small>95% Wilson '+ci(g?.ci)+'</small></button>';
 });$('recCards').innerHTML=cards.join('');$('recJson').disabled=false;
 let r=rec.result.find(x=>x.opponent===recOpp);if(!r)return;
 $('recQuality').textContent=QUAL[r.quality];$('recQuality').className='quality '+(r.quality==='supported'?'good':'');$('rankSubtitle').textContent=OP[r.opponent]+' · 完全配对 n='+r.common_n+' / '+r.target+' · '+(STATUS[rec.source_status]||rec.source_status);
 hbars('recChart',r.ranked.map(x=>({label:PO[x.policy],v:x.win_rate,ci:x.ci,color:COL[x.policy],tip:'净胜分 '+fix(x.margin,1)})),'策略单局胜率与95% Wilson区间','',{h:220});
 const notes={supported:'校正后的比较均支持领先者较其他候选策略更高的模拟胜率。',uncertain:'当前样本中存在领先策略，但尚不能确认它稳定优于所有备选策略。',insufficient:'配对样本量不足或存在未完成局，暂不作稳定优势判断。',provisional:'当前实验尚未完整完成，排名仅作运行中预览。',single:'未设置对照组，无法判断策略间差异。',empty:'等待同种子完整有效比赛。'};
 $('recReason').textContent=(r.leader?PO[r.leader]+'：':'')+notes[r.quality];
 $('recTable').innerHTML=r.ranked.filter(x=>x.vs_leader).map(x=>{let d=x.vs_leader;return '<tr><td>'+PO[x.policy]+'</td><td>'+pp(d.delta)+'</td><td>'+ppci(d.bootstrap)+'</td><td>'+esc(pval(d.p_adjusted))+'</td></tr>'}).join('')||'<tr><td colspan="4">尚无有效对照</td></tr>';
 renderDeploy(r);
 $('recShortlist').innerHTML='<strong>保留备选：</strong> '+(r.shortlist.map(x=>PO[x]).join('、')||'—')+'<br><span class="micro">未排除并不等于等效；可继续增加独立种子样本。</span>';
}

let deployBusy=false;
function renderDeploy(r){
 const policy=$('deployPolicy');policy.replaceChildren(...r.ranked.filter(x=>x.n>0).map(x=>new Option(PO[x.policy],x.policy)));
 if(r.leader)policy.value=r.leader;
 $('deployAck').checked=false;
 $('deployQuality').textContent=QUAL[r.quality];$('deployQuality').className='quality '+(r.quality==='supported'?'good':'');$('deployContext').textContent=OP[r.opponent]+' · MC '+rec.config.budget+' / 后继状态 · 模型 '+rec.kernel_sha256.slice(0,10);
 error('deployError','');updateDeploy();
}
function updateDeploy(){
 const r=rec?.result.find(x=>x.opponent===recOpp),p=$('deployPolicy').value,mode=$('deployMode').value;
 const row=r?.ranked.find(x=>x.policy===p);
 $('deploySeed').disabled=mode==='replay';$('deploySeedLabel').hidden=mode==='replay';$('replaySeedLabel').hidden=mode!=='replay';
 const choices=(r?.replay_games||[]).filter(g=>g.policy===p).sort((a,b)=>a.seed-b.seed);
 const sel=$('replaySeed'),prior=sel.value;sel.replaceChildren(...choices.map(g=>new Option('Seed '+g.seed+' · P'+g.initial_server+'首发 · '+g.p1+':'+g.p2,g.seed)));
 if(choices.some(g=>String(g.seed)===prior))sel.value=prior;
 const needs=r?.quality!=='supported'||p!==r?.leader;
 $('deployAckLabel').hidden=!needs;
 $('deployEvidence').textContent=row?'配对样本胜率 '+pct(row.win_rate)+' · 95% Wilson '+ci(row.ci)+' · n='+row.n+'。'+(p==='Adaptive'?'逐拍搜索九种战术并按选中分布采样。':'固定策略仅执行概率采样，不调用MC搜索。')+(rec.source_status!=='completed'?' 实验尚未完成，暂不可部署。':''):'暂无有效证据';
 $('deployGo').disabled=deployBusy||!row||rec.source_status!=='completed'||(needs&&!$('deployAck').checked)||(mode==='replay'&&!choices.length);
}
$('deployPolicy').onchange=()=>{$('deployAck').checked=false;updateDeploy()};$('deployMode').onchange=updateDeploy;$('deployAck').onchange=updateDeploy;
$('deployForm').onsubmit=async e=>{
 e.preventDefault();if(deployBusy||$('deployGo').disabled)return;
 deployBusy=true;updateDeploy();error('deployError','');
 try{const mode=$('deployMode').value;
 const d=await api('/api/advisor/deploy',post({source:rec.source,opponent:recOpp,policy:$('deployPolicy').value,mode,seed:Number($(mode==='replay'?'replaySeed':'deploySeed').value),acknowledge:$('deployAck').checked}));
 location.href=d.url;
 }catch(e){error('deployError',e.message)}finally{deployBusy=false;updateDeploy()}
};

$('recCards').onclick=e=>{let b=e.target.closest('[data-opp]');if(b&&rec){recOpp=b.dataset.opp;renderRec();}};
$('recSource').onchange=loadRec;$('recRefresh').onclick=async()=>{try{let v=await api('/api/advisor/config');sources(v.lab,$('recSource').value);await loadRec();}catch(e){error('globalError',e.message);}};
$('recJson').onclick=()=>{if(rec)download(rec,'ShuttleLab_recommendation.json')};
$('goExplain').onclick=()=>{let had=!!exp;$('expOpp').value=recOpp;tab('explanation');if(had)runExplain(null);};
function sources(s,desired){let choices=[['reference','1,500局基准实验']];if(s.latest)choices.push([s.latest,'最新本地对照实验']);if(s.active&&s.active!==s.latest)choices.push([s.active,'当前运行对照实验']);if(desired&&/^[a-f0-9]{32}$/.test(desired)&&!choices.some(x=>x[0]===desired))choices.push([desired,'指定对照实验 '+desired.slice(0,8)]);$('recSource').replaceChildren(...choices.map(([v,l])=>new Option(l,v)));$('recSource').value=choices.some(x=>x[0]===desired)?desired:(s.active||s.latest||'reference');}
function sensCfg(){return {opponent:$('sensOpp').value,games:Number($('sensGames').value),seed:Number($('sensSeed').value),repeats:Number($('sensRepeats').value)}}
function sensButtons(){let locked=!!sensJob||sensBusy;for(let el of $('sensForm').querySelectorAll('input,select,[data-games]'))el.disabled=locked;$('sensStart').disabled=locked||!conf;$('sensStop').disabled=!sensJob||sensBusy||sens?.status==='cancelling';$('sensRef').disabled=locked;for(let id of ['sensCSV','sensJSON'])$(id).disabled=!sens?.done;}
function sensPlan(){let c=sensCfg();$('sensTotal').textContent=n(12*c.games);document.querySelectorAll('[data-games]').forEach(b=>b.classList.toggle('selected',Number(b.dataset.games)===c.games));}
$('sensForm').oninput=sensPlan;document.querySelectorAll('[data-games]').forEach(b=>b.onclick=()=>{$('sensGames').value=b.dataset.games;sensPlan()});
function showSens(v){sens=v;sensJob=ACTIVE.has(v.status)?v.id:null;let s=v.summary,c=v.config;
 $('sensStatus').textContent=STATUS[v.status]||v.status;$('sensDot').className='statusdot '+(ACTIVE.has(v.status)?'running':v.status==='failed'?'bad':v.status==='cancelled'?'neutral':'');$('sensCount').textContent=n(v.done)+' / '+n(v.total)+' 计算单元';$('sensFill').style.width=100*v.done/v.total+'%';
 $('sensMeta').textContent='比赛 '+n(s.attempted)+' / '+n(c.games*12)+' · 规划 '+n(s.planning_done)+' / '+n(c.repeats*3)+' · 上限未解决采样 '+n(s.capped);
 $('sensElapsed').textContent='耗时 '+sec(v.elapsed_seconds)+(v.eta_seconds!=null?' · 估计剩余 '+sec(v.eta_seconds):'');
 $('sensLabel').textContent=v.source==='reference'?'预置真实敏感性实验':'本地敏感性实验';$('sensConfig').textContent=OP[c.opponent]+' · '+c.games+'局/条件 · Seed '+c.seed+' · '+c.repeats+'次规划重复';
 $('sensN').textContent=n(s.valid);$('sensP').textContent=n(s.planning_done);$('sensMC').textContent=n(s.rollouts);
 let ps=s.planning,gs=s.groups,budgets=conf.budgets,lev=conf.levels;
 let g=(policy,strength,budget)=>gs.find(r=>r.policy===policy&&r.strength===strength&&r.budget===budget);
 let rate=x=>({y:x?.win_rate,ci:x?.ci,n:x?.n}),df=(x,k)=>({y:x[k],ci:x[k]==null||x[k+'_sd']==null?null:[Math.max(0,x[k]-x[k+'_sd']),x[k]+x[k+'_sd']],n:x.n});
 let pmax=Math.max(.005,...ps.flatMap(x=>['mae','regret'].map(k=>(x[k]||0)+(x[k+'_sd']||0))));pmax=Math.ceil(pmax*200)/200;
 pointChart('planChart',[{name:'估计 MAE',color:'#57a9d6',values:ps.map(x=>df(x,'mae'))},{name:'选择遗憾',color:'#e7b76a',values:ps.map(x=>df(x,'regret'))}],budgets.map(String),'规划误差和选择遗憾 (pp)',{max:pmax,axis:x=>(x*100).toFixed(1),fmt:x=>fix(x*100,3)+' pp',cifmt:ppci});
 pointChart('budgetChart',[{name:'AI 动态决策',color:COL.Adaptive,values:budgets.map(b=>rate(g('Adaptive',1,b)))},{name:'固定进攻',color:COL.Attack,values:budgets.map(()=>rate(g('Attack',1,512)))}],budgets.map(String),'搜索预算与完整单局胜率');
 pointChart('styleChart',[{name:'AI 动态决策',color:COL.Adaptive,values:lev.map(l=>rate(g('Adaptive',l,512)))},{name:'固定进攻',color:COL.Attack,values:lev.map(l=>rate(g('Attack',l,512)))}],lev.map(String),'对手风格强度与完整单局胜率');
 let dif=lev.map(l=>g('Adaptive',l,512)?.paired_vs_fixed).map(d=>({y:d?.delta,ci:d?.ci,n:d?.n}));let m=Math.ceil(Math.max(.1,...dif.flatMap(d=>[(d.y||0),...(d.ci||[])].filter(x=>x!=null).map(Math.abs)))*10)/10;
 pointChart('gainChart',[{name:'AI − 固定进攻',color:COL.Adaptive,values:dif}],lev.map(String),'配对胜率差 (pp)',{min:-m,max:m,axis:x=>pp(x),fmt:x=>pp(x)+' pp',cifmt:ppci});
 $('planTable').innerHTML=ps.map(x=>'<tr><td>'+x.budget+'</td><td>'+n(x.n)+'</td><td>'+fix(x.mae==null?null:x.mae*100,3)+'</td><td>'+fix(x.regret==null?null:x.regret*100,3)+'</td><td>'+fix(x.seconds,3)+'</td><td>'+n(x.rollouts==null?null:Math.round(x.rollouts))+'</td></tr>').join('');
 $('sensTable').innerHTML=gs.map(x=>'<tr><td>'+x.strength.toFixed(1)+'</td><td class="'+(x.policy==='Adaptive'?'adaptive':'')+'">'+PO[x.policy]+'</td><td>'+(x.policy==='Attack'?'—':x.budget)+'</td><td>'+n(x.n)+' / '+n(x.attempted)+'</td><td>'+pct(x.win_rate)+'</td><td>'+ci(x.ci)+'</td><td>'+fix(x.mean_search_ms,3)+'</td></tr>').join('');
 sensButtons();if(v.error)error('sensError',v.error);
}
async function pollSens(id,t){if(t!==sensToken)return;try{let v=await api('/api/advisor/sensitivity/'+id);if(t!==sensToken)return;showSens(v);if(ACTIVE.has(v.status))setTimeout(()=>pollSens(id,t),750);}catch(e){if(t!==sensToken)return;error('sensError',e.message);if(e.status!==404&&sensJob)setTimeout(()=>pollSens(id,t),1600);else{sensJob=null;sensButtons();}}}
async function loadSens(id){error('sensError','');sensBusy=true;sensButtons();let t=++sensToken;try{await pollSens(id,t);}finally{sensBusy=false;sensButtons();}}
$('sensRef').onclick=()=>loadSens('reference');
$('sensForm').onsubmit=async e=>{e.preventDefault();if(sensBusy||sensJob)return;error('sensError','');sensBusy=true;sensButtons();let t=++sensToken;try{let v=await api('/api/advisor/sensitivity',post(sensCfg()));sensJob=v.id;await pollSens(v.id,t);}catch(e){error('sensError',e.message);if(e.reply?.active){sensJob=e.reply.active;await pollSens(sensJob,t);}}finally{sensBusy=false;sensButtons();}};
$('sensStop').onclick=async()=>{if(!sensJob)return;let id=sensJob,t=++sensToken;sensBusy=true;sensButtons();try{showSens(await api('/api/advisor/sensitivity/'+id+'/cancel',post({})));if(sensJob)pollSens(id,t);}catch(e){error('sensError',e.message);pollSens(id,t);}finally{sensBusy=false;sensButtons();}};
for(let fmt of ['CSV','JSON'])$('sens'+fmt).onclick=()=>{if(sens?.done)location.href='/api/advisor/sensitivity/'+sens.id+'/export/'+fmt.toLowerCase();};
function expCfg(branch){let d={state:Number($('expState').value),opponent:$('expOpp').value,strength:Number($('expStrength').value),budget:Number($('expBudget').value),seed:Number($('expSeed').value)};if(branch)d.branch=branch;return d;}
const stateName=s=>TECH[s.previous]+' → '+TECH[s.current]+' · '+(s.stroke===8?'8+':s.stroke)+' 拍';
const sourceName={first:'一阶回退',second:'二阶统计',global:'全局回退'};
async function runExplain(branch){if(!conf)return;let t=++expToken;error('expError','');$('expRun').disabled=true;try{let a=await api('/api/advisor/explain',post(expCfg(branch)));if(t!==expToken)return;exp=a;renderExp();}catch(e){if(t===expToken)error('expError',e.message);}finally{if(t===expToken)$('expRun').disabled=false;}}
$('expForm').onsubmit=e=>{e.preventDefault();runExplain(null);};$('expJSON').onclick=()=>{if(exp)download(exp,'ShuttleLab_decision_explanation.json')};
function renderExp(){let a=exp,s=a.state,b=a.branch;
 $('expJSON').disabled=false;$('stateContext').textContent=stateName(s);$('stateSupport').textContent=sourceName[s.source]+' · 训练计数 '+n(s.support)+' · P1击球后';
 $('branchContext').textContent=TECH[b.branch]+' · '+pct(b.branch_probability);$('branchSupport').textContent=stateName(b.state)+' · P2击球后 · '+sourceName[b.state.source]+' n='+n(b.state.support);
 hbars('predChart',a.prediction.map(x=>({label:TECH[x.technique],v:x.predicted,color:x.technique===b.branch?'#52d6b9':'#5b92af',branch:x.supported?x.technique:null,tip:x.supported?'点击选择该分支':'训练支持为0'})),'对手条件动作预测概率','',{h:235});
 $('predTable').innerHTML=a.prediction.map(x=>'<tr class="'+(x.technique===b.branch?'chosen-row':'')+'"><td>'+TECH[x.technique]+'</td><td>'+pct(x.markov)+'</td><td>'+pct(x.rf)+'</td><td>'+pct(x.hybrid)+'</td><td>'+pct(x.predicted)+'</td></tr>').join('');
 $('termNote').textContent='P1击球后继续 '+pct(s.terminal.continue)+' / P1直接得分 '+pct(s.terminal.p1_win)+' / P2直接得分 '+pct(s.terminal.p2_win)+'。预测的动作概率条件于继续发生。所选分支：'+TECH[b.branch]+'，其后的继续概率 '+pct(b.state.terminal.continue)+'。';
 if(!b.can_plan){$('chosenContext').textContent='无需应答';$('chosenSupport').textContent='此状态在模型中不会继续';empty('candidateChart','此分支回合必然终止，无候选回应');$('actionTable').innerHTML='<tr><td colspan="8">无后继动作</td></tr>';$('selectedScore').textContent='—';$('anchorGain').textContent='—';$('searchCost').textContent='—';$('decisionNote').textContent='该分支无需执行蒙特卡洛搜索。';return;}
 $('chosenContext').textContent=CAND(a.selected);$('chosenSupport').textContent='条件得分 '+pct(a.selected_score)+' · '+a.decision.post_states+' 后继状态';
 hbars('candidateChart',a.candidates.map(x=>({label:CAND(x.strategy),v:x.score,ci:x.interval,color:x.strategy===a.selected?'#52d6b9':x.strategy==='Attack'?'#e9ab57':'#7694a5',audit:x.exact,tip:'精确值 '+pct(x.exact)})),'候选战术 MC 估计与动作传播近似区间（金点为Bellman审计）','',{h:310});
 $('selectedScore').textContent=pct(a.selected_score);$('anchorGain').textContent=pp(a.gain)+' pp';$('searchCost').textContent=n(a.decision.rollouts);
 $('decisionNote').innerHTML='<strong>'+esc(CAND(a.selected))+'</strong> 在当前MC样本评分最高（并列时优先固定进攻锚策略）。相对固定进攻：'+pp(a.gain)+' pp，近似差值区间 '+ppci(a.gain_interval)+' pp。'+(a.supported_advantage?'区间支持对所有其他候选的正向优势。':'至少一个候选差值区间含零，不能确认优势稳定。')+'<br><span class="micro">金点为Bellman审计；精确选择遗憾 '+fix(a.exact_regret*100,3)+' pp · '+fix(a.decision.planning_ms,2)+' ms · 规划上限 '+n(a.decision.capped_rollouts)+' · 后续P1固定进攻</span>';
 $('actionTable').innerHTML=a.actions.map(x=>'<tr><td>'+TECH[x.technique]+'</td><td>'+n(x.resolved)+' / '+n(x.attempted)+'</td><td>'+pct(x.estimate)+'</td><td>'+ci(x.interval)+'</td><td>'+pct(x.baseline)+'</td><td>'+pct(x.selected)+'</td><td class="'+(x.selected-x.baseline>=0?'positive':'negative')+'">'+pp(x.selected-x.baseline)+' pp</td><td>'+pct(x.exact)+'</td></tr>').join('');
}
$('predChart').addEventListener('click',e=>{let b=e.target.closest('[data-branch]');if(b)runExplain(b.dataset.branch);});$('predChart').addEventListener('keydown',e=>{if((e.key==='Enter'||e.key===' ')&&e.target.dataset.branch){e.preventDefault();runExplain(e.target.dataset.branch);}});
async function init(){try{conf=await api('/api/advisor/config');$('connection').innerHTML='<i></i>本地AI引擎已连接';$('model').textContent=conf.model_states+' 个可达状态 · 同一模型内核';$('kernelLabel').textContent='Model '+conf.kernel_sha256.slice(0,12);
 let desired=new URLSearchParams(location.search).get('source');sources(conf.lab,desired);
 $('expState').replaceChildren(...conf.states.map(s=>new Option(stateName(s)+' · n='+s.support,s.id)));$('expState').value='0';
 sensButtons();sensPlan();tab(location.hash.slice(1)||'recommend');loadRec();if(conf.sensitivity.active||conf.sensitivity.latest||conf.sensitivity.reference)loadSens(conf.sensitivity.active||conf.sensitivity.latest||'reference');else{empty('planChart');empty('budgetChart');empty('styleChart');empty('gainChart');}
 }catch(e){$('connection').classList.add('off');$('connection').textContent='连接失败';error('globalError','请使用 lab_server.py 启动本地服务器。'+e.message);}}
sensPlan();init();
