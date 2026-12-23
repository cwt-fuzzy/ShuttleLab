'use strict';
const $=id=>document.getElementById(id),put=(id,h)=>$(id).innerHTML=h;
const zh={NET:'网前球',LIFT:'挑球',CLEAR:'高远球',ATTACK:'攻击球',DROP:'吊球',DRIVE:'平抽',SERVE:'发球',Balanced:'均衡',Attack:'进攻',Control:'控制',Markov:'马尔可夫',Adaptive:'AI 动态决策',Style:'风格修正',Hybrid:'RF + Markov'};
const name=x=>zh[x]||zh[x.split(' ')[0]]+'侧重',policy=x=>['Balanced','Attack','Control'].includes(x)?'固定'+name(x):name(x);
const pct=x=>x==null?'—':(100*x).toFixed(1)+'%',pp=x=>x==null?'—':(x>0?'+':'')+(100*x).toFixed(3),num=x=>x.toLocaleString('en-US'),sum=x=>x.reduce((v,b)=>v+b,0),maxi=v=>v.indexOf(Math.max(...v)),ratio=(x,n)=>n?x/n:null;
const table=(heads,rows,cl='')=>'<table class="'+cl+'"><thead><tr>'+heads.map(v=>'<th>'+v+'</th>').join('')+'</tr></thead><tbody>'+rows.map(v=>'<tr>'+v.map(x=>'<td>'+x+'</td>').join('')+'</tr>').join('')+'</tbody></table>';
const kpi=(title,v,n,cls='')=>'<div class="panel kpi '+cls+'"><p>'+title+'</p><strong>'+v+'</strong><small>'+n+'</small></div>';
function bar(label,v,cls){return '<div class="bar"><span>'+label+'</span><i><em class="'+cls+'" style="width:'+100*v+'%"></em></i><b>'+pct(v)+'</b></div>'}
const rows=a.rows,L=a.labels,C=a.candidates,style=a.prediction[2],conf=a.configs[0],single=a.configs.length===1;
const source={free:'自由对局',replay:'实验局复现',independent:'独立模拟'};
document.querySelector('nav a[href="/review"]')?.classList.add('on');
$('meta').textContent=(sid.includes('example')?'内置示例 · ':'')+(source[a.mode]||'模拟局')+'　/　'+(single?policy(conf.policy)+' vs '+name(conf.opp)+'型':'局中切换配置 · '+a.configs.length+' 组')+'　/　Seed '+a.seed+'　/　P'+a.first+' 首发'+(a.replay==='matched'?'　/　原记录复现一致':'')+'　/　'+(a.opponent_model==='infer'?'在线识别':'已知风格');
put('kpis',kpi('单局比分　P1 : P2','<span class="teal">'+a.score[0]+'</span> : <span class="orange">'+a.score[1]+'</span>','P'+(a.score[0]>a.score[1]?1:2)+' 获胜 · '+rows.length+' 个回合','accent')+kpi('总击球数',num(a.shots),'每回合平均 '+(a.shots/rows.length).toFixed(1)+' 拍，含发球')+kpi('对手动作 Top-1',pct(style.top1),style.n+' 次模拟应答 · 非真实测试集')+kpi('AI 战术搜索',num(a.searches),'累计 '+num(a.rolls)+' 次 MC 采样'));
$('service').textContent='发球得分　'+a.service.map(([w,n],i)=>'P'+(i+1)+'　'+w+'/'+n).join('　·　')+'　 /　最长连得 '+a.streak.join(' : ');
let current=0,shot=0;
function curve(){
 let x=i=>35+665*i/rows.length,limit=Math.ceil(Math.max(...a.score)/5)*5,y=v=>223-v*195/limit;
 let h='<svg class="chart" viewBox="0 0 740 257" aria-label="双方逐回合比分">';
 for(let j=0;j<=limit;j+=5)h+='<path d="M35 '+y(j)+'H700" stroke="var(--line)"/><text x="23" y="'+(y(j)+4)+'" text-anchor="end">'+j+'</text>';
 for(let i=0;i<=rows.length;i+=5)h+='<text x="'+x(i)+'" y="246" text-anchor="middle">'+i+'</text>';
 const sel=rows[current];h+='<path d="M'+x(sel.i)+' 16V223" stroke="var(--mut)" stroke-dasharray="3 4"/>';
 for(let k=0;k<2;k++){
 let color=k?'var(--orange)':'var(--teal)';
 h+='<path d="M35 223'+rows.map(r=>'H'+x(r.i)+'V'+y(r.score[k])).join('')+'" fill="none" stroke="'+color+'" stroke-width="2.8" stroke-linejoin="round"/>';
 h+='<circle cx="'+x(sel.i)+'" cy="'+y(sel.score[k])+'" r="5" fill="'+color+'" stroke="var(--panel)" stroke-width="2"/><text x="708" y="'+(y(a.score[k])+4)+'" style="fill:'+color+';font-weight:700">'+a.score[k]+'</text>';
 }
 rows.forEach((r,i)=>h+='<g role="button" tabindex="0" data-r="'+i+'"><title>第 '+r.i+' 回合　'+r.score.join(':')+' · '+r.length+'拍</title><rect x="'+(x(r.i)-330/rows.length)+'" y="10" width="'+665/rows.length+'" height="217" fill="transparent"/></g>');
 put('curve',h+'</svg>');
}
function key(i,j,title,note){let r=rows[i-1];return '<button class="key '+(i===current+1?'on':'')+'" data-r="'+(i-1)+'" data-j="'+(j-1)+'"><b>'+title+'　<span class="teal">第 '+i+' 回合</span></b><small>'+r.before.join(':')+' → '+r.score.join(':')+'　·　'+note+'</small></button>'}
function select(i,j){
 current=i;let r=rows[i];
 shot=j??Math.max(0,r.shots.findIndex(t=>t.decision&&t.decision.regret===r.regret));
 let s=r.shots[shot];$('rally').value=i;$('prev').disabled=!i;$('next').disabled=i===rows.length-1;
 $('rtitle').textContent='第 '+r.i+' 回合　'+r.before.join(' : ')+' → '+r.score.join(' : ');
 $('rnote').textContent='P'+r.server+' 发球 · P'+r.winner+' 得分 · '+r.length+' 拍 · '+r.searches+' 次搜索 · 选择任意一拍查看依据';
 if($('replay'))$('replay').href='/?review='+sid+'&r='+r.i+'&j='+s.j;
 put('shots',r.shots.map((v,n)=>'<button class="'+(shot===n?'on':'')+'" data-s="'+n+'"><b class="'+(v.h===1?'teal':'orange')+'">'+v.j+' / P'+v.h+'</b>'+name(v.k)+'</button>').join(''));
 const w=a.worst;
 put('keys',key(a.critical,1,'比分影响最大','局胜率差 '+pct(rows[a.critical-1].leverage))+key(a.longest,1,'最长相持',rows[a.longest-1].length+' 拍')+(w?key(w.r,w.j,'最大选择遗憾','第 '+w.j+' 拍 · '+pp(w.regret)+' pp'):key(rows.length,rows.at(-1).length,'制胜分','P'+rows.at(-1).winner+' 获胜')));
 let h='<div class="subhead"><h3>第 '+s.j+' 拍 · P'+s.h+' '+name(s.k)+'</h3><small>'+s.state+'　训练支持 n='+s.support+'　/　'+policy(s.policy)+' vs '+name(s.opp)+'型</small></div>';
 if(s.belief)h+='<div class="note">当拍对手估计　'+Object.entries(s.belief).map(([k,v])=>name(k)+' '+pct(v)).join('　')+'</div>';
 if(s.actual){
 const d=s.decision,ix=L.indexOf(s.actual);
 h+='<div class="half"><div><p>'+(s.h===1?'对手下一拍预测':'P1 应答动作分布')+' · 条件于回合继续</p>'+L.map((k,n)=>bar(name(k),s.probs[n],n===ix?'teal':'blue')).join('')+'</div><div>';
 if(d){
 const p=C.indexOf(d.pick),indices=C.map((_,n)=>n).sort((i,j)=>d.mc[j]-d.mc[i]);
 h+='<h3 class="teal">选中'+name(d.pick)+'　·　'+num(d.draws)+' 次采样</h3><div class="scroll">'+table(['候选策略','当拍 MC','赛后精确值'],indices.map(n=>[(n===p?'✓ ':'')+name(C[n]),(100*d.mc[n]).toFixed(2)+'%',(100*d.exact[n]).toFixed(2)+'%']))+'</div>';
 }else if(s.prediction){h+='<h3>预测'+name(s.prediction)+'的概率最高</h3><div class="note">P2 随后打出'+name(s.actual)+'，模型给该动作的概率为 '+pct(s.probs[ix])+'。'+(s.prediction===s.actual?'本次 Top-1 命中。':'本次 Top-1 未命中。')+'</div>'}
 else h+='<h3>'+policy(s.policy)+'</h3><p>直接按策略分布采样，本拍没有动态搜索。</p>';
 h+='</div></div><div class="note">下一拍执行 '+name(s.actual)+'（'+(s.h===1?'预测':'采样')+'概率 '+pct(s.probs[ix])+'）。'+(d?'相对固定进攻，MC 估计差 '+pp(d.gain)+' pp，精确差 '+pp(d.audit)+' pp。模型内最优候选为'+name(d.best)+'，选中方案与其相差 '+pp(d.regret)+' pp。':'')+'</div>';
 }else h+='<div class="note">本拍结束回合，P'+r.winner+' +1 分。末拍击球者 P'+s.h+'，'+(r.winner===s.h?'场内制胜':'击球方失分、出界示意')+'。无后继动作，不计入下一拍预测。</div>';
 put('detail',h);curve();
 try{history.replaceState(null,'','#r'+r.i+'s'+s.j)}catch{}
}
$('rally').innerHTML=rows.map((r,i)=>'<option value="'+i+'">第 '+r.i+' 回合 · '+r.length+' 拍</option>').join('');
$('rally').onchange=()=>select(+$('rally').value);$('prev').onclick=()=>select(current-1);$('next').onclick=()=>select(current+1);
function handle(ev){let el=ev.target.closest('[data-r],[data-s]');if(!el)return;
 if(el.dataset.s!=null)select(current,+el.dataset.s);else{select(+el.dataset.r,el.dataset.j==null?undefined:+el.dataset.j);if(el.closest('#ledger')||el.dataset.goto)$('point').scrollIntoView()}}
document.addEventListener('click',handle);document.addEventListener('keydown',ev=>{if(ev.target.matches('g[data-r]')&&ev.key==='Enter')handle(ev)});
let hash=location.hash.match(/^#r(\d+)s(\d+)$/);
if(hash&&rows[+hash[1]-1]?.shots[+hash[2]-1])select(+hash[1]-1,+hash[2]-1);
else if(a.worst)select(a.worst.r-1,a.worst.j-1);else select(a.critical-1);
const totals=a.tech.map(sum),freq=a.tech.map((t,i)=>t.map(n=>ratio(n,totals[i])));
put('tech',table(['技术','P1 次数','P1 占比','P2 次数','P2 占比'],L.map((k,i)=>[name(k),a.tech[0][i],'<b class="teal">'+pct(freq[0][i])+'</b>',a.tech[1][i],'<b class="orange">'+pct(freq[1][i])+'</b>'])));
let gap=freq[0].map((v,i)=>Math.abs(v-freq[1][i])),z=maxi(gap);
$('contrast').textContent='双方非发球样本 '+totals.join(' / ')+' 拍。'+(totals.every(Boolean)?'使用率差距最大的是'+name(L[z])+'，相差 '+(100*gap[z]).toFixed(1)+' 个百分点。':'样本不足，无法比较。');
let order=[1,7,2,5,8,6,3,9,4];
put('zones',a.zones.map((ns,p)=>'<div><b class="'+(p?'orange':'teal')+'">P'+(p+1)+' 击球 · n='+sum(ns)+'</b><div class="heat">'+order.map(i=>'<span title="区 '+i+' · '+ns[i-1]+' 拍" style="background:rgba('+(p?'202,122,51':'16,153,142')+','+(.15+.85*ns[i-1]/Math.max(1,...ns))+')">'+pct(ratio(ns[i-1],sum(ns)))+'</span>').join('')+'</div></div>').join(''));
$('zoneNote').textContent='每组颜色按各自最高频率归一化。位置来自按技术类别抽取的模拟元数据，仅供观察分布，不能据此断言球员主动压制了某个区域。';
$('prednote').textContent='同一批 '+style.n+' 个 P2 模拟应答 · Brier 分数越低越好';
put('perf',table(['概率来源','Top-1','Top-2','Brier'],a.prediction.map(v=>[v.model==='Style'&&a.opponent_model==='infer'?'在线风格融合':name(v.model),pct(v.top1),pct(v.top2),v.brier?.toFixed(4)??'—'])));
$('predtext').textContent=a.opponent_model==='infer'?'预测使用已观测球路估计的风格混合概率，P2 实际动作独立按设定风格采样。此处仍是模型内模拟评估。':'P2 的应答由风格修正后的分布采样。命中率反映本局内部的一致性，模型对真实比赛的预测能力需另看独立测试集。';
put('matrix',table(['实际 / 预测',...['网前','挑','高远','攻','吊','平抽']],a.confusion.map((row,i)=>[name(L[i]),...row.map((x,j)=>'<span style="display:block;border-radius:3px;background:rgba('+(i===j?'22,177,157':'94,144,186')+','+(.06+.7*x/Math.max(1,...row))+')">'+x+'</span>')]),'mat'));
put('audit',kpi('当拍 MC 平均差',pp(a.gain),'选中策略 − 固定进攻')+kpi('赛后精确平均差',pp(a.audit),'相同状态及延续假设','accent')+kpi('平均选择遗憾',pp(a.regret),'精确最优 − 选中策略')+kpi('回合内切换率',pct(ratio(a.switches,a.pairs)),a.switches+' 次切换 / '+a.pairs+' 对相邻决策'));
$('switch').textContent='只统计同一回合内连续的 AI 应答。';
put('groups',a.groups.length?table(['选中策略','次数','占比','精确差 / pp'],a.groups.map(x=>[name(x.name),x.n,pct(x.n/a.searches),pp(x.audit)])):'<p>本局无动态搜索记录。</p>');
put('insights',a.worst?'<div class="note">最常采用'+name(a.groups[0].name)+'，共 '+a.groups[0].n+' 次。在本局访问的状态上，选中战术相对固定进攻的精确平均差为 '+pp(a.audit)+' pp。'+(Math.abs(a.audit)<.001?'差距不足 0.1 个百分点。':'')+'</div><div class="note warn">同一批随机样本既用于选最高分又用于汇报，可能高估收益。第 '+a.worst.r+' 回合第 '+a.worst.j+' 拍的选择遗憾最大，达到 '+pp(a.worst.regret)+' pp。建议提高搜索预算后，在多组配对种子上复测。</div><button class="gap noprint" data-r="'+(a.worst.r-1)+'" data-j="'+(a.worst.j-1)+'" data-goto="1">复核该拍 ↑</button>':'<p>当前没有可复核的动态选择。固定策略不执行蒙特卡洛搜索，因此保留空值。</p>');
put('configs',table(['P1 策略','对手','预算 / 后继状态','采用配置的拍数'],a.configs.map(x=>[policy(x.policy),name(x.opp)+'型',x.policy==='Adaptive'?x.budget:'—',x.count])));
put('method','<p>采用 ShuttleSet22 训练概率表，RF 权重 0.35，二阶马尔可夫权重 0.65。按整局逐拍日志统计。发球不计入技术构成，回合终止拍没有下一拍标签。多类 Brier 为六类概率与真实模拟标签的平方误差之和再取均值。</p><p class="gap">比分影响按赢下与输掉当前分后 P1 最终局胜率的差值排序。以该分开始时的对手风格、P1 固定进攻和胜方发球规则递推至终局，只表示模型中该分的重要程度。精确值用 Bellman 迭代复核所选战术之后固定进攻时的条件回合得分率，未参与当拍选择。不能把各拍差值相加当作整局胜率提升。</p><p class="gap">数据来自模拟比赛。结论仅适用于本模型及本局，不能由单场胜负推断特定策略具有稳定优势。</p>');
put('ledger',table(['回合','发球','得分','比分','拍数','AI 搜索','比分影响'],rows.map((r,i)=>['<a href="#point" class="link" data-r="'+i+'">'+r.i+' ↗</a>','P'+r.server,'P'+r.winner,r.score.join(' : '),r.length,r.searches,pct(r.leverage)])));
window.onbeforeprint=()=>{$('log').open=true};
const linkShot=([i,j])=>'<button data-r="'+(i-1)+'" data-j="'+(j-1)+'" data-goto="1">第 '+i+' 回合 · '+j+' 拍 ↗</button>';
const common=v=>v.replies.map((n,i)=>n===Math.max(...v.replies)?name(L[i]):null).filter(Boolean).join('、');
put('answers',table(['P2 来球','涉及回合','应答数','最常回球','各占比','AI 搜索','平均遗憾 / pp','定位'],a.responses.map(v=>[name(v.incoming),v.rallies,v.count,common(v),pct(Math.max(...v.replies)/v.count),v.ai,pp(v.regret),linkShot(v.target)])));
const incoming=a.responses.filter(v=>v.incoming!=='SERVE').sort((x,y)=>y.count-x.count)[0];
$('answerText').textContent=(incoming?'在有后续应答的非发球中，P2 最常打出'+name(incoming.incoming)+'，共 '+incoming.count+' 次。P1 最常回'+common(incoming)+'，出现 '+Math.max(...incoming.replies)+' 次。':'本局没有非发球来回。')+'同一回合可有多次应答。频率描述的是本局打法，不能单独说明哪种应答更有效。平均遗憾只计算 AI 搜索拍。';
put('periods',table(['回合范围','P1 得分','P1 得分率','平均拍数','P1 攻击球 / 非发球','攻击球占比'],a.phases.map(v=>[v.start+'–'+v.end,v.wins+' / '+(v.end-v.start+1),pct(v.wins/(v.end-v.start+1)),v.length.toFixed(1),v.attack+' / '+v.p1,pct(ratio(v.attack,v.p1))])));

if(a.opponent_model==='infer'){
 $('beliefPanel').hidden=false;
 const bs=a.belief_curve,styles=['Balanced','Attack','Control'],cs=['#58e2ce','#ffb36d','#74b5f2'];
 const x=i=>40+665*i/Math.max(1,bs.length-1),y=v=>218-v*195;
 let g='<svg class="chart" viewBox="0 0 740 252" aria-label="对手风格后验概率走势">';
 for(let i=0;i<=4;i++)g+='<path d="M40 '+y(i/4)+'H704" stroke="var(--line)"/><text x="30" y="'+(y(i/4)+4)+'" text-anchor="end">'+i*25+'%</text>';
 bs.forEach((b,j)=>{if(j>0&&b.actual_style!==bs[j-1].actual_style)g+='<path d="M'+x(j)+' 22 V218" stroke="#ffdc79" stroke-dasharray="4 4"/><text x="'+Math.min(x(j)+5,620)+'" y="17" style="fill:#cba456;font-size:10px">P2 场景切换</text>';});
 styles.forEach((k,i)=>{g+='<path d="'+bs.map((b,j)=>(j?'L':'M')+x(j)+' '+y(b.belief[k])).join(' ')+'" stroke="'+cs[i]+'" stroke-width="2" fill="none"/><text x="'+(45+i*115)+'" y="245" style="fill:'+cs[i]+'">'+name(k)+'</text>'});
 put('beliefChart',g+'</svg>');
 const last=bs.at(-1);
 $('beliefSummary').textContent=last?'累计 '+a.observations+' 次观测，最终估计 '+styles.map(k=>name(k)+' '+pct(last.belief[k])).join('、')+'。混合概率为模型内相对可能性，不代表真实风格认证。':'未观测到 P2 非发球应答。';
 $('method').insertAdjacentHTML('beforeend','<p class="gap">在线识别在每次 P2 非发球应答时，用该来球的风格条件概率更新三类权重，并加入 6% 的均匀切换先验。精确决策复核使用该拍的风格混合后验作为后继模型。</p>');
}
