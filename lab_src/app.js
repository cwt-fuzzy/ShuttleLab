'use strict';
const $=id=>document.getElementById(id);
const OP={Balanced:'均衡型',Attack:'进攻型',Control:'控制型'};
const PO={Markov:'马尔可夫',Balanced:'固定均衡',Attack:'固定进攻',Control:'固定控制',Adaptive:'AI 动态决策'};
const SHORT={Markov:'马尔可夫',Balanced:'均衡',Attack:'进攻',Control:'控制',Adaptive:'AI 决策'};
const COLOR={Markov:'#809dad',Balanced:'#549cc8',Attack:'#e9ab57',Control:'#79a78d',Adaptive:'#52d6b9'};
const ON=new Set(['queued','running','cancelling']);
const num=n=>n==null?'—':Number(n).toLocaleString('en-US');
const pct=n=>n==null?'—':(n*100).toFixed(1)+'%';
const pp=n=>n==null?'—':(n>0?'+':'')+(n*100).toFixed(1);
const fix=(n,d=1)=>n==null?'—':n.toFixed(d);
const ci=a=>a&&a[0]!=null?pct(a[0])+'–'+pct(a[1]):'—';
const time=n=>n==null?'—':n<60?n.toFixed(1)+' s':Math.floor(n/60)+'m '+Math.floor(n%60)+'s';
let data=null,sel={opp:'Balanced',policy:'Adaptive',base:'Markov'},job=null,serial=0,pending=false;
let online=false;
function setOnline(v){online=v;$('connection').classList.toggle('off',!v);$('connection').innerHTML='<i></i>'+(v?'本地引擎已连接':'引擎连接中断');buttons();}
function warning(t){$('formError').textContent=t||'';$('formError').hidden=!t;}
function cfg(){return {opponents:[...document.querySelectorAll('[name=opponent]:checked')].map(x=>x.value),policies:[...document.querySelectorAll('[name=policy]:checked')].map(x=>x.value),games:Number($('games').value),budget:Number($('budget').value),seed:Number($('seed').value),service:$('service').value};}
function plan(){let c=cfg(),g=c.opponents.length*c.policies.length;$('oppCount').textContent=c.opponents.length+'/3';$('policyCount').textContent=c.policies.length+'/5';$('totalGames').textContent=num(g*c.games);$('totalGroups').textContent=g+' 组 × '+c.games+' 局';document.querySelectorAll('[data-n]').forEach(b=>b.classList.toggle('selected',Number(b.dataset.n)===c.games));buttons();}
function buttons(){let locked=pending||!!job;for(let x of $('configForm').querySelectorAll('input,select,[data-n]'))x.disabled=locked;let c=cfg();$('startBtn').disabled=locked||!online||!c.opponents.length||!c.policies.length;$('cancelBtn').disabled=!job||!online||pending||data?.status==='cancelling';$('referenceBtn').disabled=locked||!online;for(const id of ['csvBtn','jsonBtn'])$(id).disabled=!data||!data.done||!online; }
async function api(path,opt){let r=await fetch(path,opt),v=await r.json();if(!r.ok){let err=new Error(v.error||('HTTP '+r.status));err.reply=v;err.status=r.status;throw err;}return v;}
function selopts(id,items,label,val){let el=$(id);el.replaceChildren(...items.map(x=>new Option(label[x],x)));el.value=items.includes(val)?val:items[0]||'';return el.value;}
function choose(){let c=data?.config||{opponents:[],policies:[]};sel.opp=selopts('oppFilter',c.opponents,OP,sel.opp);sel.policy=selopts('policyFilter',c.policies,PO,sel.policy);sel.base=selopts('baseFilter',c.policies,PO,sel.base);}
function groups(){return data?.summary?.groups||[]}
function group(o,p){return groups().find(g=>g.opponent===o&&g.policy===p);}
function pair(o,p,b){return data?.summary?.paired?.[o+'|'+p+'|'+b];}
function update(v){data=v;$('batchReport').hidden=v.status!=='completed';$('batchReport').href='/report/experiment/'+v.id;$('advisorLink').href='/advisor?source='+encodeURIComponent(v.id);let s=v.summary,c=v.config,active=ON.has(v.status);job=active?v.id:null;setOnline(true);
  $('sourceBadge').textContent=v.source==='reference'?'预置基准 · 真实模拟':'本地批量实验';
  $('statusDot').className='statusdot '+(active?'running':v.status==='failed'?'bad':v.status==='cancelled'?'neutral':'');
  $('statusTitle').textContent={queued:'排队中',running:'计算中',cancelling:'正在停止',cancelled:'已停止',completed:'实验完成',failed:'实验失败'}[v.status]||v.status;
  $('progressMode').textContent=v.source==='reference'?'预置参考结果':active?'后台运行':'本地实验结果';
  $('progressCount').textContent=num(v.done)+' / '+num(v.total);let progress=Math.round(v.done/v.total*100);
  $('progressFill').style.width=progress+'%';$('progressFill').parentElement.setAttribute('aria-valuenow',progress);
  let last=v.current?.split('|');$('progressDetail').textContent=(active&&last?.length===2?'最近完成 '+OP[last[0]]+' · '+PO[last[1]]+' · ':'')+'有效 '+num(s.valid)+' 局 · 排除 '+num(s.invalid)+' 局';
  $('elapsed').textContent='耗时 '+time(v.elapsed_seconds);$('eta').textContent='预计剩余 '+(active?time(v.eta_seconds):'—');
  $('validKpi').textContent=num(s.valid);$('validSub').textContent='目标 '+num(v.total)+' · 排除 '+num(s.invalid);
  $('pointsKpi').textContent=num(s.points);$('strokesSub').textContent='累计击球 '+num(s.strokes);
  $('rolloutsKpi').textContent=num(s.rollouts);$('searchesSub').textContent='动态搜索 '+num(s.searches)+(s.capped_rollouts?' · 上限 '+num(s.capped_rollouts):'');
  $('datasetLabel').textContent=v.source==='reference'?'基准实验结果':'当前实验结果';
  $('datasetConfig').textContent=c.opponents.length*c.policies.length+' 组 × '+c.games+' 局 · MC '+c.budget+' · Seed '+c.seed+' · '+({Alternate:'交替发球',P1:'P1先发',P2:'P2先发'}[c.service]);
  $('kernelLabel').textContent='Model '+v.kernel_sha256.slice(0,12);
  if(v.error)warning(v.error);choose();draw();buttons();
}
function empty(id,msg='等待有效比赛数据'){$(id).innerHTML='<div class="empty">'+msg+'</div>';}
function heat(p){if(p==null)return '#172737';let a=p<.5?[38,59,105]:[49,129,161],b=p<.5?[49,129,161]:[53,197,166],t=p<.5?2*p:2*p-1;return 'rgb('+a.map((n,i)=>Math.round(n+(b[i]-n)*t)).join(',')+')';}
function matrix(){let el=$('matrix'),c=data?.config;if(!c){empty('matrix');return;}el.style.gridTemplateColumns='minmax(68px,1.2fr) repeat('+c.opponents.length+',minmax(0,1fr))';let html='<div></div>'+c.opponents.map(o=>'<div class="head">'+OP[o]+'</div>').join('');
for(let p of c.policies){html+='<div class="rowname '+(p==='Adaptive'?'adaptive-name':'')+'">'+PO[p]+'</div>';for(let o of c.opponents){let g=group(o,p);html+='<button type="button" data-group="'+o+'|'+p+'" style="background:'+heat(g?.win_rate)+'" class="'+(sel.opp===o&&sel.policy===p?'selected':'')+'" title="'+OP[o]+' / '+PO[p]+' / '+num(g?.n)+' 局">'+pct(g?.win_rate)+'<small>n = '+num(g?.n)+'</small></button>';}}
el.innerHTML=html;$('matrixCaption').textContent='已选 '+OP[sel.opp]+' · '+PO[sel.policy]+'。点击单元格同步分析。';}
const grid='#344b5e',label='#a7bfce',white='#e5f3f4';
function ts(x,y,t,opts=''){return '<text x="'+x+'" y="'+y+'" fill="'+label+'" font-size="11" '+opts+'>'+t+'</text>';}
function line(x1,y1,x2,y2,stroke=grid,extra=''){return '<line x1="'+x1+'" y1="'+y1+'" x2="'+x2+'" y2="'+y2+'" stroke="'+stroke+'" '+extra+'/>';}
function rect(x,y,w,h,color){return '<rect x="'+x+'" y="'+y+'" width="'+Math.max(0,w)+'" height="'+h+'" fill="'+color+'" rx="3"/>';}
function svg(id,body,title){$(id).innerHTML='<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 460 230" role="img" aria-label="'+title+'" font-family="Arial, Microsoft YaHei, sans-serif"><title>'+title+'</title><rect width="460" height="230" fill="#121f2e" rx="7"/>'+body+'</svg>';}
function whisk(x0,x1,y){return line(x0,y,x1,y,white,'stroke-width="1.4"')+line(x0,y-4,x0,y+4,white)+line(x1,y-4,x1,y+4,white);}
function win(){let gs=groups().filter(g=>g.opponent===sel.opp);if(!gs.some(g=>g.n)){empty('winChart');return;}
let L=94,R=399,T=14,B=197,scale=x=>L+(R-L)*x,step=(B-T)/gs.length,body='';
for(let i=0;i<=4;i++){let x=scale(i/4);body+=line(x,T,x,B)+ts(x,213,i*25+'%','text-anchor="middle"');}
gs.forEach((g,i)=>{let y=T+step*(i+.5);body+=ts(L-8,y+4,SHORT[g.policy],'text-anchor="end"');if(g.win_rate==null)return;let x=scale(g.win_rate);body+='<g data-group="'+g.opponent+'|'+g.policy+'" style="cursor:pointer"><title>'+PO[g.policy]+' · '+pct(g.win_rate)+' · 95% CI '+ci(g.ci)+' · n='+g.n+'</title>'+rect(L,y-9,x-L,18,COLOR[g.policy])+whisk(scale(g.ci[0]),scale(g.ci[1]),y)+ts(452,y+4,pct(g.win_rate),'font-weight="bold" text-anchor="end"')+'</g>';});
svg('winChart',body,OP[sel.opp]+' · P1 胜率（95% Wilson 区间）');}
function delta(){let p=data?.config?.policies.filter(x=>x!==sel.base)||[],rows=p.map(x=>({p:x,d:pair(sel.opp,x,sel.base)}));if(!rows.some(x=>x.d?.delta!=null)){empty('deltaChart',p.length?'等待配对比赛数据':'选择至少两种策略进行对照');$('pairNote').textContent='同组种子配对后统计胜率差异。';return;}
let m=Math.max(0.05,...rows.flatMap(x=>[x.d?.delta,...(x.d?.ci||[])].filter(z=>z!=null).map(Math.abs))),bound=Math.min(1,Math.ceil(m*10)/10),L=94,R=405,T=14,B=197,X=v=>L+(v+bound)/(2*bound)*(R-L),step=(B-T)/rows.length,body='';
for(let i=-2;i<=2;i++){let val=bound*i/2,x=X(val);body+=line(x,T,x,B,i===0?'#a6bfc9':grid,i===0?'stroke-dasharray="4 3"':'')+ts(x,213,pp(val),'text-anchor="middle"');}
rows.forEach(({p,d},i)=>{let y=T+step*(i+.5);body+=ts(L-8,y+4,SHORT[p],'text-anchor="end"');if(d?.delta==null)return;let x=X(d.delta),zero=X(0);body+='<g data-group="'+sel.opp+'|'+p+'" style="cursor:pointer"><title>'+PO[p]+' 相对 '+PO[sel.base]+' '+pp(d.delta)+' pp · n='+d.n+'</title>'+rect(Math.min(x,zero),y-9,Math.max(1,Math.abs(x-zero)),18,COLOR[p])+(d.ci[0]==null?'':whisk(X(d.ci[0]),X(d.ci[1]),y))+'<circle cx="'+x+'" cy="'+y+'" r="3" fill="'+white+'"/>'+ts(452,y+4,pp(d.delta),'text-anchor="end" font-weight="bold"')+'</g>';});
svg('deltaChart',body,OP[sel.opp]+' · 相对 '+PO[sel.base]+' 的配对胜率差 (pp)');$('pairNote').textContent=rows.some(x=>x.d?.n&&x.d.n<10)?'配对数少于 10 时仅展示差值，不计算区间。':'区间跨零时，暂不能确认胜率存在稳定提升。';}
function hist(){let g=group(sel.opp,sel.policy);if(!g?.points){empty('histChart');$('conditionStats').innerHTML='';return;}
let labels=data.summary.hist_labels,a=g.histogram.map(n=>n/g.points),L=40,R=446,T=12,B=193,m=Math.max(.1,Math.ceil(Math.max(...a)*10)/10),Y=v=>B-(B-T)*v/m,step=(R-L)/a.length,body='';
for(let i=0;i<=4;i++){let y=Y(m*i/4);body+=line(L,y,R,y)+ts(L-5,y+4,Math.round(m*i/4*100)+'%','text-anchor="end"');}
a.forEach((v,i)=>{let x=L+(i+.5)*step;body+='<g><title>'+labels[i]+' 拍 · '+num(g.histogram[i])+' 回合 · '+pct(v)+'</title>'+rect(x-step*.32,Y(v),step*.64,B-Y(v),COLOR[g.policy])+ts(x,Y(v)-5,pct(v),'text-anchor="middle" font-size="10"')+ts(x,210,labels[i],'text-anchor="middle" font-size="10"')+'</g>';});
svg('histChart',body,OP[sel.opp]+' · '+PO[sel.policy]+' · 回合拍数分布');$('conditionStats').innerHTML=[['平均拍数',fix(g.mean_length)],['平均净胜分',fix(g.mean_margin)],['回合得分率',pct(g.point_share)]].map(([l,v])=>'<div><small>'+l+'</small><b>'+v+'</b></div>').join('');}
function table(){let gs=groups();$('groupCount').textContent=gs.length+' 组';$('tableBody').innerHTML=gs.length?gs.map(g=>'<tr tabindex="0" data-group="'+g.opponent+'|'+g.policy+'" class="'+(g.opponent===sel.opp&&g.policy===sel.policy?'highlight':'')+'"><td>'+OP[g.opponent]+'</td><td class="'+(g.policy==='Adaptive'?'adaptive':'')+'">'+PO[g.policy]+'</td><td>'+num(g.n)+' / '+num(g.attempted)+'</td><td>'+pct(g.win_rate)+'</td><td>'+ci(g.ci)+'</td><td>'+fix(g.mean_margin)+'</td><td>'+fix(g.mean_length)+'</td><td>'+num(g.searches)+'</td></tr>').join(''):'<tr><td colspan="8">等待实验结果</td></tr>';}
function draw(){matrix();win();delta();hist();table();let d=pair(sel.opp,'Adaptive',sel.base);$('deltaKpi').textContent=pp(d?.delta);$('deltaKpi').className=d?.delta>0?'positive':d?.delta<0?'negative':'';$('deltaSub').textContent=OP[sel.opp]+' · 对比 '+PO[sel.base]+(d?' · n='+d.n:'');}
function selectGroup(key){[sel.opp,sel.policy]=key.split('|');choose();draw();}
for(let id of ['matrix','winChart','deltaChart','tableBody']){$(id).addEventListener('click',e=>{let x=e.target.closest('[data-group]');if(x)selectGroup(x.dataset.group)});$(id).addEventListener('keydown',e=>{if((e.key==='Enter'||e.key===' ')&&e.target.dataset.group){e.preventDefault();selectGroup(e.target.dataset.group);}});}
for(const [id,k] of [['oppFilter','opp'],['baseFilter','base'],['policyFilter','policy']])$(id).onchange=e=>{sel[k]=e.target.value;draw();};
$('configForm').addEventListener('input',plan);$('quickGames').onclick=e=>{let x=e.target.closest('[data-n]');if(x){$('games').value=x.dataset.n;plan();}};
async function poll(id,token){if(token!==serial)return;try{let v=await api('/api/lab/jobs/'+id);if(token!==serial)return;update(v);if(ON.has(v.status))setTimeout(()=>poll(id,token),650);}catch(e){if(token!==serial)return;setOnline(false);if(e.status===404){job=null;warning(e.message);buttons();}else{warning('连接暂时中断，正在重试…');setTimeout(()=>poll(id,token),1500);}}}
async function reference(){let t=++serial;warning('');pending=true;buttons();try{let v=await api('/api/lab/reference');if(t===serial)update(v);}catch(e){warning(e.message);if(e.status!==404&&e.status!==400)setOnline(false);}finally{pending=false;buttons();}}
$('referenceBtn').onclick=reference;
$('configForm').onsubmit=async e=>{e.preventDefault();if(job||pending)return;warning('');pending=true;buttons();let t=++serial;try{let v=await api('/api/lab/jobs',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(cfg())});job=v.id;await poll(job,t);}catch(e){if(e.status===409&&e.reply.active){job=e.reply.active;await poll(job,t);}else warning(e.message);}finally{pending=false;buttons();}};
$('cancelBtn').onclick=async()=>{if(!job)return;let id=job,t=++serial;pending=true;buttons();try{let v=await api('/api/lab/jobs/'+id+'/cancel',{method:'POST'});if(t===serial)update(v);if(ON.has(v.status))poll(id,t);}catch(e){warning(e.message);poll(id,t);}finally{pending=false;buttons();}};
for(let fmt of ['csv','json'])$(fmt+'Btn').onclick=()=>{if(data?.done)location.href='/api/lab/export/'+data.id+'/'+fmt;};
document.querySelectorAll('[data-svg]').forEach(b=>b.onclick=()=>{let node=$(b.dataset.svg).querySelector('svg');if(!node){warning('该图暂无可导出的有效数据');return;}let url=URL.createObjectURL(new Blob([new XMLSerializer().serializeToString(node)],{type:'image/svg+xml;charset=utf-8'})),a=document.createElement('a');a.href=url;a.download='ShuttleLab_'+b.dataset.svg+'_'+sel.opp+'_'+sel.policy+'.svg';a.click();setTimeout(()=>URL.revokeObjectURL(url),1000);});
async function init(){try{let c=await api('/api/lab/config');setOnline(true);$('kernelLabel').textContent='Model '+c.kernel_sha256.slice(0,12);if(c.active||c.latest){job=c.active;await poll(c.active||c.latest,++serial);}else await reference();}catch(e){setOnline(false);warning('请确认 lab_server.py 正在运行，然后刷新页面。');}}
plan();init();
