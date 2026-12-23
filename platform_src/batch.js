'use strict';
const $=id=>document.getElementById(id),put=(id,h)=>$(id).innerHTML=h;
const zh={NET:'网前球',LIFT:'挑球',CLEAR:'高远球',ATTACK:'攻击球',DROP:'吊球',DRIVE:'平抽',SERVE:'发球',Balanced:'均衡',Attack:'进攻',Control:'控制',Markov:'马尔可夫',Adaptive:'AI 动态决策',Style:'风格修正',Hybrid:'RF + Markov'};
const name=x=>zh[x]||zh[x.split(' ')[0]]+'侧重',policy=x=>['Balanced','Attack','Control'].includes(x)?'固定'+name(x):name(x);
const pct=x=>x==null?'—':(100*x).toFixed(1)+'%',pp=x=>x==null?'—':(x>0?'+':'')+(100*x).toFixed(3),num=x=>x.toLocaleString('en-US'),sum=x=>x.reduce((v,b)=>v+b,0),maxi=v=>v.indexOf(Math.max(...v)),ratio=(x,n)=>n?x/n:null;
const table=(heads,rows,cl='')=>'<table class="'+cl+'"><thead><tr>'+heads.map(v=>'<th>'+v+'</th>').join('')+'</tr></thead><tbody>'+rows.map(v=>'<tr>'+v.map(x=>'<td>'+x+'</td>').join('')+'</tr>').join('')+'</tbody></table>';
const kpi=(title,v,n,cls='')=>'<div class="panel kpi '+cls+'"><p>'+title+'</p><strong>'+v+'</strong><small>'+n+'</small></div>';
function bar(label,v,cls){return '<div class="bar"><span>'+label+'</span><i><em class="'+cls+'" style="width:'+100*v+'%"></em></i><b>'+pct(v)+'</b></div>'}
const c=a.config,t=a.summary;
$('meta').textContent=c.opponents.length+' 类对手 × '+c.policies.length+' 种策略 × '+c.games+' 局 · 种子 '+c.seed+'–'+(c.seed+c.games-1);
put('kpis',kpi('有效单局',num(t.valid),'排除 '+t.invalid+' 局','accent')+kpi('总击球',num(t.strokes),'按有效比赛统计')+kpi('动态搜索',num(t.searches),'仅 AI 策略调用')+kpi('MC 采样',num(t.rollouts),'各后继状态合计'));
$('design').textContent='使用 ShuttleSet22 训练的 RF 与马尔可夫混合模型，在相同种子与首发条件下比较 P1 各策略的模拟单局胜率。采用'+({P1:'P1 首发',P2:'P2 首发',Alternate:'交替首发'}[c.service])+'，每球得分，21 分且领先两分，30 分封顶。动态策略每个后继状态采样 '+c.budget+' 次，固定策略直接按动作分布采样。';
const quality={uncertain:'尚不能确认样本领先者稳定优于全部备选。',supported:'在本实验模型和校正标准下，领先者相对其他候选均有统计支持。',insufficient:'完整配对不足，不作稳定优势判断。',single:'只有一个策略，缺少对照。',empty:'没有共同有效比赛。'};
put('results',a.result.map(r=>{
 let best=r.ranked[0],leaders=r.ranked.filter(x=>x.wins===best.wins).map(x=>policy(x.policy)).join('、');
 return '<div class="panel"><div class="subhead"><h2>'+name(r.opponent)+'型对手</h2><small>共同有效配对 '+r.common_n+' / '+r.target+' 局</small></div>'+r.ranked.map(x=>bar(policy(x.policy),x.win_rate,x.policy==='Adaptive'?'teal':'blue')).join('')+'<div class="scroll gap">'+table(['策略','获胜局数','95% Wilson','领先者减本组 / pp','95% 配对区间 / pp','校正 p'],r.ranked.map(x=>{
 let d=x.vs_leader;return [policy(x.policy),x.wins,x.n?x.ci.map(pct).join('–'):'—',d?pp(d.delta):'—',d&&d.bootstrap[0]!=null?d.bootstrap.map(pp).join(' 至 '):'—',d?d.p_adjusted.toPrecision(3):'—']
 }))+'</div><div class="note">'+(best.n?'最高样本胜率 '+pct(best.win_rate)+'，对应'+leaders+'。':'')+quality[r.quality]+'</div></div>';
}).join(''));
put('raw',table(['对手','策略','有效 / 已算','胜率','平均净胜分','平均拍数','回合得分率','搜索次数'],t.groups.map(x=>[name(x.opponent),policy(x.policy),x.n+' / '+x.attempted,pct(x.win_rate),x.mean_margin?.toFixed(2)??'—',x.mean_length?.toFixed(2)??'—',pct(x.point_share),num(x.searches)])));
