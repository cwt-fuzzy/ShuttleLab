/* Pure adjudication helpers. Geometry is illustrative; score and winner are model records. */
((root)=>{
'use strict';
function terminal(score){return Math.max(...score)>=30||(Math.max(...score)>=21&&Math.abs(score[0]-score[1])>=2)}
function pointOf(r){
 const last=r.strokes.at(-1),winner=r.winner;
 if(!winner)return null;
 if(!last||![1,2].includes(winner)||![1,2].includes(last.hitter))throw Error('回合胜负记录无效');
 if(last.outcome&&last.outcome!=='P'+winner)throw Error('终止记录与回合胜方不一致');
 const before=r.score_before,after=before?.slice();
 if(!before||before.length!==2||terminal(before))throw Error('回合起始比分无效');
 after[winner-1]++;
 if(!r.score_after||!after.every((v,i)=>v===r.score_after[i]))throw Error('回合胜方与加分记录不一致');
 const point={winner,loser:3-winner,last_hitter:last.hitter,terminal:winner===last.hitter?'HIT_WIN':'RECV_WIN',
  visual:winner===last.hitter?'in':'out',score_before:before,score_after:after,next_server:winner,game_over:terminal(after)};
 if(r.point_award){
  const x=r.point_award;
  for(const k of Object.keys(point))if(JSON.stringify(point[k])!==JSON.stringify(x[k]))throw Error('计分凭证不一致 '+k);
 }
 return point;
}
function landing(point,zone,hitter,type){
 const side=hitter===1?-1:1;
 const inX=Math.max(-2.36,Math.min(2.36,zone.x));
 let z=side*Math.max(.35,Math.min(6.42,Math.abs(zone.z)));
 if(type==='SERVE')z=side*Math.max(2.03,Math.abs(z));
 if(point?.visual==='out'){
  // The kernel has no measured reason/trajectory. Use a clearly visible outside-singles fault.
  if(['CLEAR','LIFT','SERVE'].includes(type))z=side*7.22;
  else return {x:(zone.x>=0?1:-1)*3.36,y:.035,z,kind:'out'};
  return {x:inX,y:.035,z,kind:'out'};
 }
 return {x:inX,y:.035,z,kind:point?'in':'unresolved'};
}
function scoreboard(r,landed){
 const point=pointOf(r);
 return {score:landed&&point?point.score_after:r.score_before,point:landed?point:null,
  server:r.server||r.strokes[0]?.hitter||1};
}
const api={terminal,pointOf,landing,scoreboard};
if(typeof module!=='undefined'&&module.exports)module.exports=api;
else root.ShuttleScore=api;
})(globalThis);
