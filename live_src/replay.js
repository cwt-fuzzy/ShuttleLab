(()=>{
'use strict';
const rules=ShuttleScore;
const T=THREE,{V,POSES,clamp,deg,makeWorld,basic,sr,mesh,canvas2d,tex}=ShuttleArena;
const $=id=>document.getElementById(id),box=$('stage'),canvas=$('court'),ctx=$('overlay').getContext('2d');
const {games,zones}=window.MATCH;
const zh={NET:'网前球',LIFT:'挑球',CLEAR:'高远球',ATTACK:'攻击球',DROP:'吊球',DRIVE:'平抽',SERVE:'发球',Balanced:'均衡',Control:'控制',Attack:'进攻',Markov:'马尔可夫',Adaptive:'智能决策'};
const styleName=k=>zh[k]||zh[k.split(' ')[0]]+'侧重',pct=x=>(100*x).toFixed(1)+'%',pad=i=>String(i).padStart(2,'0');
const colors={NET:'#a3ffc5',LIFT:'#74efff',CLEAR:'#54e8ff',ATTACK:'#ff8555',DROP:'#ffe079',DRIVE:'#c0abff',SERVE:'#e3fffb'};
const team=['#24e4ed','#ff8e44'];
const Z=[1,7,2,5,8,6,3,9,4],sort=o=>Object.entries(o).sort((a,b)=>b[1]-a[1]);
function zonePos(i,h){const j=Z.indexOf(i),s=h===1?1:-1;return V(s*((j%3)-1)*1.72,0,-s*(Math.floor(j/3)+.5)*6.7/3)}
function heat(dist){
 let probs=Array(9).fill(0);
 for(let [k,p] of Object.entries(dist)){let cnt=zones[k],tot=cnt.reduce((a,b)=>a+b,0);for(let i=0;i<9;i++)probs[i]+=p*cnt[i]/tot}
 return probs;
}
const renderer=new T.WebGLRenderer({canvas,antialias:true,powerPreference:'high-performance'});
renderer.outputEncoding=T.sRGBEncoding;renderer.toneMapping=T.NoToneMapping;
renderer.shadowMap.enabled=true;renderer.shadowMap.type=T.PCFSoftShadowMap;
const W=makeWorld(),{scene,players,stadium,ground,shuttle}=W;
// Stable viewport and explicit quality profiles. Contact shadows remain available in all profiles.
const profiles={smooth:{ratio:.85,pixels:820000,shadow:0,shadowHz:0,points:32},balanced:{ratio:1,pixels:1200000,shadow:1024,shadowHz:24,points:42},high:{ratio:1.5,pixels:2200000,shadow:2048,shadowHz:60,points:60}};
let quality='balanced',lastShadow=-Infinity,resizeCount=0,hudClock=-Infinity,scoreKey='',buttonKey='',cameraKey='',cameraRevision=0;
const perf={frames:0,appended:0,fullBuilds:0,prefetches:0,requestsReady:0,lateWaits:0,lateWaitMs:0,canvasResizes:0,shotTransitions:0};
let lateSince=null,lastRTT=120;
const write=(id,value)=>{const n=$(id),v=String(value);if(n.textContent!==v)n.textContent=v};
const hidden=(id,value)=>{const n=$(id);if(n.hidden!==!!value)n.hidden=!!value};
const disable=(id,value)=>{const n=$(id);if(n.disabled!==!!value)n.disabled=!!value};
const setClass=(id,name,value)=>{const n=$(id);if(n.classList.contains(name)!==!!value)n.classList.toggle(name,!!value)};
let cachedPoint=null;

const cam=new T.PerspectiveCamera(30,1,.05,95);
let w,h,dpr,mode='broadcast',angle=0,phi=0,radius=1,aim=V(),drag,selected=0,frame=0,dirty=true,animCam=0,fromPos=V(),fromTar=V(),camTar=V(),oldFov=30;
const views={broadcast:'转播',top:'战术俯视',behind:'后场',side:'侧面',player:'球员特写',free:'自由'};
const timeLabel=x=>pad(Math.floor(x/60))+':'+pad(Math.floor(x%60))+'.'+Math.floor((x%1)*10);
let game=0,ri=4,index=0,time=0,duration=0,series=[],playing=false,rate=1,inspection=false,loop=false,wait=0,strokes=[],rally,prev=-1;
const presets=[{pose:'ready',pos:'center'},{pose:'ready',pos:'center'}];
const status={heat:false,guide:true,trail:true,labels:true,arena:true,net:true,ball:true,zoom:true,fx:true,shadow:true};
const check=(k,v)=>document.querySelectorAll('[data-'+k+']').forEach(b=>{b.classList.toggle('active',b.dataset[k]===String(v));b.setAttribute('aria-pressed',String(b.dataset[k]===String(v)))});
const smooth=x=>{x=clamp(x,0,1);return x*x*(3-2*x)},mix=(a,b,t)=>a+(b-a)*t;
const lerp=(a,b,t)=>a.clone().lerp(b,t);
function poseMix(a,b,t){let d={};for(let k in a)d[k]=a[k].map((v,i)=>mix(v,b[k][i],t));return d}
const poses={SERVE:POSES.serve,NET:POSES.lunge,LIFT:{...POSES.lunge,handR:[.34,.84,.60],racket:[.18,-.12,.7]},ATTACK:POSES.overhead,CLEAR:{...POSES.overhead,racket:[.05,.78,.17]},DROP:{...POSES.overhead,racket:[.15,.54,.45]},DRIVE:{...POSES.ready,elR:[.46,1.21,.13],handR:[.55,1.32,.37],racket:[.48,.06,.58]}};
// Blend joint positions, but move the shaft along a spherical arc to avoid a sudden flip.
function blendSwing(a,b,q){
 const p=poseMix(a,b,q),v=V(...a.racket).normalize(),to=V(...b.racket).normalize();
 const rot=new T.Quaternion().setFromUnitVectors(v,to);
 p.racket=v.applyQuaternion(new T.Quaternion().slerp(rot,q)).toArray();
 return p;
}
function swing(type,dt){
 let hit=poses[type],r=POSES.ready;
 if(dt<-.45||dt>.38)return r;
 let high=['ATTACK','DROP','CLEAR'].includes(type),low=['NET','LIFT'].includes(type);
 let prep=high?{...hit,elR:[.45,1.58,-.15],handR:[.37,1.78,-.20],racket:[-.28,-.22,-.55],handL:[-.29,1.7,.33],elL:[-.29,1.48,.23]}:
 {...hit,elR:[.38,1.11,-.04],handR:[.47,low?.79:1.1,.19],racket:[.52,-.38,-.22]};
 let follow=high?{...hit,elR:[.25,1.36,.29],handR:[.02,1.21,.45],racket:[-.62,-.36,.1]}:{...hit,elR:[.29,1.2,.28],handR:[.13,1.39,.46],racket:[-.32,.54,.48]};
 // Accelerate through impact. Preserve the exact contact pose at dt = 0.
 const d=dt<-.16?blendSwing(r,prep,smooth((dt+.45)/.29)):
   dt<0?blendSwing(prep,hit,((dt+.16)/.16)**2):
   dt<.19?blendSwing(hit,follow,1-(1-dt/.19)**2):
   blendSwing(follow,r,smooth((dt-.19)/.19));
 return d;
}
function contact(type,h,root){
 let p=poses[type],rot=h==1?Math.PI:0;
 return V(...p.handR).add(V(...p.racket).normalize().multiplyScalar(.48)).applyAxisAngle(V(0,1,0),rot).add(root);
}
function flight(a,b,type){
 const u=a.z/(a.z-b.z),base=mix(a.y,b.y,u),rise={ATTACK:.17,CLEAR:3.65,LIFT:3.18,NET:.43,SERVE:.67,DROP:.61,DRIVE:.30}[type];
 let apex=Math.max(rise,(1.74-base)/Math.max(.01,4*u*(1-u)));
 return t=>{const f=1-(1-t)**(type==='ATTACK'?1.64:1.32),v=lerp(a,b,f);v.y+=4*f*(1-f)*apex;return v;};
}
function prepare(appendFrom=0){
 rally=liveMode?{...liveState.rally,strokes:[...liveState.rally.strokes,...(liveState.pending?[liveState.pending]:[])]}:games[game].rallies[ri];strokes=rally.strokes;
 const keep=Math.max(0,Math.min(appendFrom,series.length,strokes.length));
 let start=keep?series[keep-1].end:.65;
 if(keep)perf.appended++;else perf.fullBuilds++;
 const prefix=series.slice(0,keep);
 series=prefix.concat(strokes.slice(keep).map((s,offset)=>{
  const i=keep+offset;
  const before=strokes[i-1],h=s.hitter,side=h===1?1:-1;
  const distribution=(h===2?before?.opponent_prediction:null)||before?.executed_next_distribution||{SERVE:1};
  const zone=Number(s.sampled_metadata.zone),freq=heat(distribution),best=freq.indexOf(Math.max(...freq))+1;
  const area=Z.includes(zone)?zone:zones[s.type].indexOf(Math.max(...zones[s.type]))+1;
  const z=zonePos(area,h);
  let root=i?zonePos(Z.includes(before.sampled_metadata.zone)?before.sampled_metadata.zone:seriesZone(before.type),3-h):V(.63*side*(rally.score_before[h-1]%2?-1:1),0,side*2.78);
  let high=['ATTACK','CLEAR','DROP'].includes(s.type);
  if(i){root.z=side*clamp(Math.abs(root.z)+.62,high?3.05:1.58,s.type==='NET'?2.55:6.17);root.x=clamp(root.x+side*.38,-2.10,2.10);}
  let a=contact(s.type,h,root);if(s.type==='ATTACK')a.y+=.175;
  return {s,i,h,side,root,a,zone,area,z,distribution,freq,best,decision:before?.decision,forecast:before?.opponent_prediction,fixed:before?.fixed_policy};
 }));
 const point=rules.pointOf(rally);cachedPoint=point;
 for(let i=keep;i<series.length;i++){
  const e=series[i];
  let nx=series[i+1];
  const land=rules.landing(nx?null:point,e.z,e.h,e.s.type);
  e.b=nx?nx.a.clone():V(land.x,land.y,land.z);
  e.terminal=nx?null:point;

  e.path=flight(e.a,e.b,e.s.type);e.start=start;
  let dist=e.a.distanceTo(e.b);
  let sec={SERVE:1.08,ATTACK:.72,NET:.68,DRIVE:.76,CLEAR:1.36,LIFT:1.36,DROP:.98}[e.s.type];
  if(e.s.type==='SERVE'&&Math.abs(e.b.z)>4)sec=1.26;
  e.sec=Math.max(sec,dist/16);
  if(nx&&i>=1)e.sec=Math.max(e.sec,nx.root.distanceTo(series[i-1].root)/5.0-series[i-1].sec+.23);
  if(liveMode&&nx){
   const center=V(-nx.side*.08,0,nx.side*3.3), prior=series[i-1];
   const ready=prior?lerp(prior.root,center,smooth((prior.sec-.17)/1.3)*.52):center;
   e.sec=Math.max(e.sec,ready.distanceTo(nx.root)/5+.12);
  }
  e.end=start+=e.sec;
  let chosen=sort(e.distribution)[0][0];e.alternative=flight(e.a,zonePos(e.best,e.h).setY(.035),chosen);
  e.projectionCache=null;
 }
 if(liveMode){
  const n=liveState.rally.strokes.length;
  liveLimit=series[n-1].end+(liveState.pending?0:.9);
  duration=liveLimit;
 }else duration=start+.9;
}
function seriesZone(k){return zones[k].indexOf(Math.max(...zones[k]))+1}
function place(p,h,t){
 const mine=series.filter(e=>e.h===h),side=h===1?1:-1,center=V(-side*.08,0,side*3.3);
 let nxt=mine.find(e=>e.start>=t),last=mine.filter(e=>e.start<t).pop(),closest=last&&(!nxt||t-last.start<nxt.start-t)?last:nxt;
 let dt=closest?t-closest.start:9,root=center.clone(),walk=0;
 if(last&&nxt){
  let phase=clamp((t-last.start-.095)/(nxt.start-last.start-.2),0,1),u=smooth(phase);
  root=lerp(last.root,nxt.root,u);let recovery=clamp((nxt.start-last.start-1.05)*.35,0,.52);
  root.lerp(center,recovery*Math.sin(Math.PI*phase)**2);walk=Math.sin(Math.PI*phase)*Math.min(1,last.root.distanceTo(nxt.root)*.55+recovery);
 }else if(nxt){
  if(nxt.i===0)root=nxt.root.clone();
  else {let q=smooth((t-.36)/(nxt.start-.48));root.lerp(nxt.root,q);walk=Math.sin(Math.PI*q);}
 }else if(last){let q=smooth((t-last.start-.17)/1.3);root=lerp(last.root,center,q*.52);walk=.62*Math.sin(q*Math.PI)}
 if(liveMode){
  const active=series[Math.min(liveState.rally.strokes.length-1,Math.max(0,series.findLastIndex(e=>t>=e.start)))];
  const elapsed=Math.max(0,t-active.start);
  if(active.h===h){
   const u=smooth((elapsed-.17)/1.3);
   root=lerp(active.root,center,u*.52);walk=.62*Math.sin(Math.PI*u);
   closest=active;dt=t-active.start;
  }else{
   const past=series[active.i-1],next=series[active.i+1];
   const ready=past?lerp(past.root,center,smooth((past.sec-.17)/1.3)*.52):center.clone();
   const u=smooth(elapsed/active.sec);
   root=next?lerp(ready,next.root,u):ready;walk=next?Math.sin(Math.PI*u)*Math.min(1,ready.distanceTo(next.root)*.55):0;
   if(next&&next.h===h&&next.start-t<=.45){closest=next;dt=t-next.start}
   else if(past){closest=past;dt=t-past.start}
  }
 }
 let pose=closest?swing(closest.s.type,dt):POSES.ready;
 if(closest&&closest.s.type==='ATTACK'&&Math.abs(dt)<.30){
   const jump=.175*Math.cos(dt*Math.PI/.60)**2;root.y+=jump;
 }
 let d=poseMix(pose,pose,0),clock=t*15,energy=walk*smooth(Math.abs(dt)/.24);
 for(const [k,sg] of [['L',1],['R',-1]]){
  let wave=sg*Math.sin(clock)*energy,up=Math.max(0,sg*Math.cos(clock))*energy;
  d['ank'+k][2]+=.36*wave;d['ank'+k][1]+=.15*up;d['knee'+k][2]+=.19*wave+.09*up;d['knee'+k][1]+=.1*up;d['hand'+k][2]-=.10*wave;
 }
 const over=closest&&['ATTACK','CLEAR','DROP'].includes(closest.s.type);
 const turn=dt<0?-Math.sin(Math.PI*smooth((dt+.4)/.4)):Math.sin(Math.PI*smooth(dt/.35));
 const yaw=(over?.34:.15)*turn,axis=V(0,1,0);
 // Counter-rotate the planted ankles in body space so the feet do not swivel with the shoulders.
 for(const k of ['L','R']){
  d['ank'+k]=V(...d['ank'+k]).applyAxisAngle(axis,-yaw).toArray();
  d['knee'+k]=V(...d['knee'+k]).applyAxisAngle(axis,-yaw*.6).toArray();
 }
 p.body.rotation.y=yaw;
 p.setPosition(root.x,root.z,h===1?Math.PI:0);p.setPose(d);
 for(const k of ['L','R']){
  const shoe=p.parts[k].foot;
  shoe.position.y=Math.max(0,d['ank'+k][1]-.105);shoe.rotation.y-=yaw;
 }
 p.body.position.y=root.y+energy*.039*Math.abs(Math.cos(clock));p.root.updateMatrixWorld(true);
}
function shadow(width,depth,alpha){
 let [a,c]=canvas2d(128,128);let grad=c.createRadialGradient(64,64,0,64,64,64);grad.addColorStop(0,'rgba(0,0,0,1)');grad.addColorStop(.45,'rgba(0,0,0,.59)');grad.addColorStop(1,'rgba(0,0,0,0)');c.fillStyle=grad;c.fillRect(0,0,128,128);
 let m=mesh(new T.PlaneGeometry(width,depth),new T.MeshBasicMaterial({map:tex(a),transparent:true,opacity:alpha,depthWrite:false}),scene,false);m.rotation.x=-Math.PI/2;m.position.y=.021;return m;
}
const feet=players.map(p=>[shadow(.43,.59,.71),shadow(.43,.59,.71),shadow(1.6,.93,.32)]),ballShadow=shadow(.4,.32,.5);
for(let s of [-1,1]){let m=shadow(.85,1.25,.79);m.position.x=s*3.05;ground.net.attach(m)}
let ns=shadow(8,.34,.32);ns.position.z=-.35;ground.net.attach(ns);
const aim0=V(0,.68,0);
function fitCamera(pos,target,fov,ar){
 // Frame the court and a fixed high-clear envelope once per view; no per-shot zoom pulse.
 if((inspection&&mode!=='broadcast')||mode==='player'||mode==='free'||mode==='top')return fov;
 let maxUp=0,maxDown=0,maxSide=0,forward=target.clone().sub(pos).normalize(),right=forward.clone().cross(V(0,1,0)).normalize(),up=right.clone().cross(forward).normalize();
 const include=(point,weight=1)=>{
  let v=point.clone().sub(pos),d=v.dot(forward);if(d<.1)return;
  let vertical=Math.atan(v.dot(up)/d);
  maxUp=Math.max(maxUp,vertical*weight);maxDown=Math.max(maxDown,-vertical);
  maxSide=Math.max(maxSide,Math.atan(Math.abs(v.dot(right)/d)/ar));
 };
 for(let x of [-3.05,3.05])for(let z of [-6.7,6.7])include(V(x,0,z));
 if(mode==='broadcast')for(let x of [-2.25,2.25])include(V(x,2.65,-6.18));
 if(!inspection){
  for(let x of [-3.36,3.36])for(let z of [-7.22,7.22])include(V(x,0,z));
  for(let z of [-1.7,0,1.7])include(V(0,5.8,z));
  include(V(0,6.2,0));
 }
 let half=Math.max(deg(fov*.5),(maxUp+maxDown)*.565,maxSide*1.10),shift=Math.max(0,maxUp-half*.87);
 if(mode==='broadcast'){
  // Tight frame with different safe margins for the far racket and near baseline.
  half=Math.max(deg(fov*.5),(maxUp+maxDown)/1.825,maxSide*1.12);
  shift=clamp(0,maxUp-half*.91,half*.915-maxDown);
 }
 let dist=target.distanceTo(pos);target.addScaledVector(up,dist*Math.tan(shift));return 2*T.MathUtils.radToDeg(half);
}
function cameraPreset(k){
 mode=k;check('view',k);$('viewName').textContent=views[k];animCam=performance.now();fromPos.copy(cam.position);fromTar.copy(camTar);oldFov=cam.fov;dirty=true;
}
function camera(now){
 const stable=mode!=='player'&&mode!=='free';
 const key=[mode,w,h,selected,inspection].join('|');
 if(stable&&!animCam&&cameraKey===key)return;
 cameraKey=key;cameraRevision++;
 const sign=selected? -1:1;
 let target=aim0.clone(),pos=V(4.25,9.55,17.8),fov=30;
 let ar=w/h;
 if(mode==='broadcast'){
  const yaw=deg(clamp(26+(ar-1.86)*16,17,29.8));
  pos.set(20*Math.sin(yaw),8.45,20*Math.cos(yaw));target.set(-.29,.55,1.1);fov=23.5;
 }else if(mode==='top'){pos.set(0,19,.025);target.set(0,0,0);fov=46}
 else if(mode==='side'){pos.set(17.7,6.3,.01);fov=32}
 else if(mode==='behind'){pos.set(0,4.9,12.7*sign);target.set(0,.95,1.4*sign);fov=37}
 else if(mode==='player'){target.copy(players[selected].root.position).add(V(0,1.15,0));pos.copy(target).add(V(2.03*sign,1.02,-4.15*sign));fov=38}
 else{target.copy(aim);pos.copy(V().setFromSphericalCoords(radius,phi,angle)).add(target);fov=oldFov}
 if(mode!=='free'&&mode!=='player')fov=T.MathUtils.radToDeg(2*Math.atan(Math.tan(deg(fov)/2)*Math.max(1,(mode==='side'?1.55:1.1)/ar)));
 fov=fitCamera(pos,target,fov,ar);
 const q=animCam?smooth((now-animCam)/490):1;
 if(q<1){pos=lerp(fromPos,pos,q);target=lerp(fromTar,target,q);fov=mix(oldFov,fov,q);dirty=true}else animCam=0;
 camTar.copy(target);cam.position.copy(pos);cam.fov=fov;cam.aspect=ar;cam.updateProjectionMatrix();cam.lookAt(target);cam.updateMatrixWorld(true);
 for(const a of stadium.sides){let c=pos[a.axis]*a.sign;a.group.visible=(mode==='broadcast'&&a.axis==='x'&&pos.x<10.05&&pos.y>7)||c<(a.axis==='x'?5.15:8.7)||pos.y>16}
 stadium.roof.visible=pos.y<5&&mode==='free'&&radius<10;
}
function free(){if(mode==='free')return;aim.copy(camTar);const s=new T.Spherical().setFromVector3(cam.position.clone().sub(aim));angle=s.theta;phi=s.phi;radius=s.radius;oldFov=cam.fov;mode='free';check('view','free');$('viewName').textContent=views.free;animCam=0}
canvas.onpointerdown=e=>{free();drag=[e.clientX,e.clientY,e.button===2||e.shiftKey];canvas.setPointerCapture(e.pointerId)};
canvas.onpointermove=e=>{if(!drag)return;let x=e.clientX-drag[0],y=e.clientY-drag[1];drag[0]=e.clientX;drag[1]=e.clientY;
 if(drag[2]){aim.addScaledVector(V(1,0,0).applyQuaternion(cam.quaternion),-x*radius*.001);aim.addScaledVector(V(0,1,0).applyQuaternion(cam.quaternion),y*radius*.001);aim.y=clamp(aim.y,0,3);aim.x=clamp(aim.x,-4,4);aim.z=clamp(aim.z,-7,7)}else{angle-=x*.006;phi=clamp(phi-y*.006,.001,1.48)}dirty=true};
canvas.onpointerup=canvas.onpointercancel=()=>drag=null;canvas.oncontextmenu=e=>e.preventDefault();canvas.ondblclick=()=>cameraPreset('broadcast');
canvas.onwheel=e=>{e.preventDefault();free();radius=clamp(radius*Math.exp(e.deltaY*.001),2.5,33);dirty=true};
function configureQuality(value){
 quality=profiles[value]?value:'balanced';
 const profile=profiles[quality],enabled=!!profile.shadow&&status.shadow;
 renderer.shadowMap.enabled=enabled;W.key.castShadow=enabled;renderer.shadowMap.autoUpdate=false;
 if(profile.shadow&&W.key.shadow.mapSize.x!==profile.shadow){
  W.key.shadow.map?.dispose();W.key.shadow.map=null;W.key.shadow.mapSize.set(profile.shadow,profile.shadow);
 }
 renderer.shadowMap.needsUpdate=true;lastShadow=-Infinity;
 scene.traverse(o=>{if(o.material){const mats=Array.isArray(o.material)?o.material:[o.material];mats.forEach(m=>m.needsUpdate=true)}});
 document.body.dataset.quality=quality;cameraKey='';size();dirty=true;
}
function size(){
 const nw=Math.max(1,box.clientWidth),nh=Math.max(1,box.clientHeight),p=profiles[quality];
 const nd=Math.min(devicePixelRatio||1,p.ratio,Math.sqrt(p.pixels/(nw*nh)));
 const od=Math.min(devicePixelRatio||1,1.25);
 const rw=Math.floor(nw*nd),rh=Math.floor(nh*nd),ow=Math.floor(nw*od),oh=Math.floor(nh*od);
 if(w===nw&&h===nh&&renderer.domElement.width===rw&&renderer.domElement.height===rh&&ctx.canvas.width===ow&&ctx.canvas.height===oh)return;
 w=nw;h=nh;dpr=nd;cameraKey='';
 if(renderer.getPixelRatio()!==nd)renderer.setPixelRatio(nd);
 if(renderer.domElement.width!==rw||renderer.domElement.height!==rh)renderer.setSize(w,h,false);
 if(ctx.canvas.width!==ow||ctx.canvas.height!==oh){ctx.canvas.width=ow;ctx.canvas.height=oh;ctx.setTransform(od,0,0,od,0,0);}
 perf.canvasResizes=++resizeCount;dirty=true;
}
new ResizeObserver(size).observe(box);
size();
const project=a=>{let p=a.clone().project(cam);return [(p.x+1)*w/2,(1-p.y)*h/2,p.z]};
function line(points,col,width=2,dash=[]){
 ctx.save();ctx.beginPath();ctx.strokeStyle=col;ctx.lineWidth=width;ctx.lineCap='round';ctx.setLineDash(dash);points.forEach(([x,y],i)=>i?ctx.lineTo(x,y):ctx.moveTo(x,y));ctx.stroke();ctx.restore()
}
function dot(x,y,r,c){ctx.fillStyle=c;ctx.beginPath();ctx.arc(x,y,r,0,Math.PI*2);ctx.fill()}
let occupied=[];
function tag(x,y,name,c,small=false){
 if(x<0||x>w||y<0||y>h)return;
 ctx.save();ctx.font='600 '+(small?11:12)+'px "Microsoft YaHei","Noto Sans CJK SC",sans-serif';let tw=ctx.measureText(name).width+18,th=small?20:25;
 let found=false;
 for(const [dx,dy] of [[0,0],[0,-30],[0,30],[0,-56],[0,56],[75,0],[-75,0],[88,-36],[-88,-36]]){
  let tx=clamp(x+dx,tw/2+6,w-tw/2-6),ty=clamp(y+dy,21,h-21);
  if(occupied.some(([a,b,r,s])=>Math.abs(a-tx)<r+tw/2+4&&Math.abs(b-ty)<s+th/2+3))continue;
  x=tx;y=ty;found=true;break;
 }
 if(!found){ctx.restore();return}
 occupied.push([x,y,tw/2,th/2]);ctx.fillStyle='#04111dea';ctx.beginPath();ctx.roundRect(x-tw/2,y-th/2,tw,th,5);ctx.fill();ctx.fillStyle=c;ctx.textAlign='center';ctx.textBaseline='middle';ctx.fillText(name,x,y);ctx.restore();
}
function floorRing(c,r,col,thickness=1.3){
 const pts=[];
 for(let i=0;i<=40;i++)pts.push(project(V(c.x+Math.cos(i*Math.PI/20)*r,.045,c.z+Math.sin(i*Math.PI/20)*r)));
 line(pts,col,thickness);
}
function drawHeat(e){
 const mx=Math.max(...e.freq),full=mode==='top';
 const runner=Z.filter(n=>n!==e.best).sort((a,b)=>e.freq[b-1]-e.freq[a-1])[0];
 ctx.save();
 for(let j=0;j<9;j++){
  const n=Z[j],c=zonePos(n,e.h),p=e.freq[n-1],t=p/mx,best=n===e.best;
  const a=[[-1,-1],[1,-1],[1,1],[-1,1]].map(([x,z])=>project(c.clone().add(V(x*.846,.04,z*1.09))));
  ctx.beginPath();a.forEach(([x,y],i)=>i?ctx.lineTo(x,y):ctx.moveTo(x,y));ctx.closePath();
  ctx.fillStyle=best?'#ffb14362':n===runner?'#f6d8773c':'rgba(50,231,205,'+(.02+.14*t)+')';
  ctx.fill();ctx.lineWidth=best?1.15:.7;ctx.strokeStyle=best?'#ffdc8bac':full?'#e7ffff51':'#defefe22';ctx.stroke();
  if(!full)continue;
  let [x,y]=project(c);
  const cellW=Math.abs(a[1][0]-a[0][0]),cellH=Math.abs(a[2][1]-a[1][1]);
  y+=Math.sign(c.z)*cellH*.30;
  const font=clamp(cellW*.24,8,12);
  ctx.font='600 '+font+'px Arial';ctx.textAlign='center';ctx.textBaseline='middle';
  const r=Math.min(cellW*.49,ctx.measureText(pct(p)).width/2+5);
  ctx.fillStyle=best?'#573d13db':'#07332eb8';
  ctx.beginPath();ctx.roundRect(x-r,y-font*.75,2*r,font*1.5,4);ctx.fill();
  ctx.fillStyle=best?'#fff4b3':'#eefcf8';ctx.fillText(pct(p),x,y,2*r-3);
 }
 ctx.restore();
 if(!full){
  const c=zonePos(e.best,e.h),[x,y]=project(c);
  // Offset the caption towards the sideline, keeping the target clear.
  tag(x+(x<w*.5?-33:33),y-14,pct(mx),'#ffe39d',true);
 }
}
function draw(e,u){
 ctx.clearRect(0,0,w,h);
 if(inspection)return;
 const close=mode==='player'||mode==='free'&&radius<7,full=status.heat&&mode==='top';
 const c=colors[e.s.type],pos=project(shuttle.position),dest=project(e.b),a=project(e.a);
 occupied=[[100,76,100,76],[w-102,32,102,32],[w-66,h-43,66,43],[115,h-35,115,35],[pos[0],pos[1],12,12]];
 for(let p of players){const [x,y]=project(p.root.position.clone().add(V(0,1.05,0)));occupied.push([x,y,17,mode==='top'?17:40]);}
 if(!close&&!full){
  for(let k=0;k<=10;k++){
   const [x,y]=project(e.path(k/10));
   occupied.push([x,y,6,5]);
  }
  if(e.decision&&status.guide){
   const [x,y]=project(e.alternative(1));occupied.push([x,y,10,8]);
  }
 }
 if(status.heat&&!close)drawHeat(e);
 const n=profiles[quality].points;
 // In a fixed camera the projected shot paths do not change until the next stroke.
 const paths=(entry)=>{
  const key=cameraRevision+'|'+n;
  if(entry.projectionCache?.key!==key)entry.projectionCache={key,main:Array.from({length:n+1},(_,j)=>project(entry.path(j/n))),alt:Array.from({length:n+1},(_,j)=>project(entry.alternative(j/n)))};
  return entry.projectionCache;
 };
 const pc=paths(e),part=(lo,hi)=>[project(e.path(lo)),...pc.main.slice(Math.floor(lo*n)+1,Math.ceil(hi*n)),project(e.path(hi))];
 if(!close&&status.trail&&e.i>0&&u<.24){
  const prior=series[e.i-1];ctx.save();ctx.globalAlpha=.28*(1-u/.24);line(paths(prior).main,colors[prior.s.type],1.5);ctx.restore();
 }
 if(!close&&status.guide&&e.decision){
  const pts=pc.alt,t=pts.at(-1),s=pts[pts.length-4],ang=Math.atan2(t[1]-s[1],t[0]-s[0]);
  const gold='#ffe397c9';
  line(pts,'#ffdf85a6',1.25,[4,6]);
  line([[t[0]-8*Math.cos(ang-.52),t[1]-8*Math.sin(ang-.52)],t,[t[0]-8*Math.cos(ang+.52),t[1]-8*Math.sin(ang+.52)]],gold,1.45);
  floorRing(e.alternative(1),.19,gold);
 }
 if(!close&&status.trail){
  line(part(u,1),c+'43',1.15);
  if(u>0){
   const run=part(0,u);
   line(run,'#04253755',3.6);line(run,c,2.1);
   ctx.save();ctx.globalAlpha=.46;
   line(part(Math.max(0,u-.18),u),c,3.8);
   ctx.restore();
  }
  const foot=e.b.clone().setY(.045);
  floorRing(foot,.19+.055*u,'#fff8dbca',1.5);
  line([project(foot),dest],'#ffffff71',1,[2,4]);
 }
 if(status.ball&&pos[2]<1){
  let [x,y]=pos;ctx.save();ctx.shadowColor=c;ctx.shadowBlur=5;dot(x,y,status.zoom?3.7:2.4,'#fffde8');ctx.restore();
 }
 const dt=time-e.start;
 if(status.fx&&dt>=0&&dt<.21&&a[2]<1){
  const q=dt/.21,fade=1-q;
  ctx.save();ctx.globalAlpha=fade;
  let glow=ctx.createRadialGradient(a[0],a[1],0,a[0],a[1],14);
  glow.addColorStop(0,'#fffdf8b8');glow.addColorStop(.25,c+'65');glow.addColorStop(1,c+'00');dot(a[0],a[1],14,glow);
  ctx.strokeStyle='#fff9d7';ctx.lineWidth=1.7;ctx.beginPath();ctx.arc(a[0],a[1],4+q*13,0,Math.PI*2);ctx.stroke();

  if(!full&&w>560&&status.labels&&(!close||selected===e.h-1)){
   const km=Math.round(3.6*e.path(.001).distanceTo(e.a)/(.001*e.sec));
   ctx.globalAlpha=Math.min(1,fade*3);
   tag(a[0]+(a[0]<w/2?62:-62),a[1]-29-6*q,'出拍 ≈ '+km+' km/h','#fff3c7',true);
  }
  ctx.restore();
 }
 if(!close&&status.fx&&time>=e.end&&(!liveMode||!liveState.pending)){
  const q=clamp((time-e.end)/.9,0,1);
  const out=e.terminal?.visual==='out',col=out?'#ff835f':'#66f6c8';
  ctx.save();ctx.globalAlpha=1-q*.9;
  floorRing(e.b,.18+.66*Math.sqrt(q),col,2.2);
  floorRing(e.b,.12+.43*q,col,1.7);
  ctx.restore();floorRing(e.b,.22,col,2.3);dot(dest[0],dest[1],3.5,'#fffbe8');
  if(e.terminal&&dest[2]<1)tag(dest[0],dest[1]-18,out?'出界 · 示意':'场内 · 示意',col,true);
 }
 if(!close&&status.labels&&!full)players.forEach((p,i)=>{const [x,y]=project(p.root.position.clone().add(V(0,1.06,0)));tag(x+(x>w*.56?-1:1)*(mode==='top'?36:44),y,'P'+(i+1),team[i],true)});
}
function panel(e){
 let s=e.s,who=e.h-1,dec=e.decision,fixed=e.fixed;
 $('type').textContent=zh[s.type];$('type').style.color=colors[s.type];$('who').textContent='P'+e.h+'  /  第 '+(index+1)+' 拍';
 $('num').textContent=pad(index+1)+' / '+(liveMode&&liveState.pending?'…':pad(strokes.length));$('shot').textContent='第 '+(index+1)+' 拍 · '+zh[s.type];
 $('action').textContent=dec?styleName(dec.selected_strategy):e.forecast?'对手动作预测':fixed?'固定'+styleName(fixed):'发球起始';
 $('hint').textContent=dec?'P1 战术选择 · 预计本回合得分率':e.forecast?'P2 击球分布 · 条件于回合继续':fixed?'P1 固定策略 · 条件于回合继续':'发球方由模型中的上一分决定';
 $('list').innerHTML=sort(dec?.candidate_win_probability||e.forecast||(fixed?e.distribution:{SERVE:1})).slice(0,3).map(([k,v],j)=>'<div class="item"><span>'+styleName(k)+'</span><div><i style="width:'+100*v+'%;background:'+(j?'#536d81':dec?'#ffdc79':'#47ded5')+'"></i></div><b>'+pct(v)+'</b></div>').join('');
 $('zone').textContent='最高区域频率 '+pct(Math.max(...e.freq));$('model').textContent=dec?'AI 已选策':e.forecast?'AI 预测':fixed?'固定策略':'开始回合';
 $('path').style.color=colors[s.type];
 $('playedText').textContent='执行 · '+zh[s.type];
 $('guideText').textContent=dec?'推荐 · '+styleName(dec.selected_strategy):'';
 $('who').parentElement.style.borderColor=team[who];$('rec').hidden=!dec||!status.guide;
 $('legend').hidden=!status.trail&&(!dec||!status.guide);$('compare').textContent=dec?'打出'+zh[s.type]+'的采样概率为 '+pct(e.distribution[s.type])+'。战术会改变各类技术的使用概率。':e.forecast?'模型预测中，'+zh[sort(e.forecast)[0][0]]+'的概率最高。本拍对手打出'+zh[s.type]+'。':fixed?'固定策略采样 '+zh[s.type]+'，采样概率为 '+pct(e.distribution[s.type])+'。':'进入下一拍后查看模型预测和战术选择。';
 $('heatmap').innerHTML=Z.map(z=>'<span style="background:rgba(45,208,181,'+(.06+.47*e.freq[z-1]/Math.max(...e.freq))+')">'+pct(e.freq[z-1])+'</span>').join('');
 $('heatSide').textContent=(e.forecast?'预测热区':'落点热区')+' · P'+(3-e.h)+' 半场';
 $('summary').textContent=liveMode?'第 '+(ri+1)+' 回合 / 已算 '+liveState.rally.strokes.length+' 拍':'模拟回合 '+pad(ri+1)+'  /  '+strokes.length+' 拍';
 showLiveDecision(e);
}
function render(now){
 dirty=false;perf.frames++;let idx=series.findLastIndex(e=>time>=e.start);index=Math.min(liveMode?liveState.rally.strokes.length-1:series.length-1,Math.max(0,idx));let e=series[index],u=clamp((time-e.start)/e.sec,0,1);
 if(prev!==index){panel(e);prev=index;perf.shotTransitions++;}
 const refreshHud=now-hudClock>=83||!playing;if(refreshHud)hudClock=now;
 if(!inspection){players.forEach((p,i)=>place(p,i+1,time));shuttle.position.copy(e.path(u));const vel=e.path(Math.min(u+.001,1)).sub(e.path(Math.max(u-.001,0)));shuttle.quaternion.setFromUnitVectors(V(0,-1,0),vel.clone().normalize());
 if(refreshHud)write('speed',time<e.start||time>e.end?'—':Math.round(3.6*vel.length()/((Math.min(u+.001,1)-Math.max(u-.001,0))*e.sec))+' km/h');
 }else{
  players.forEach((p,i)=>{const s=presets[i],z=[3.4,1.53,5.55][['center','front','rear'].indexOf(s.pos)];p.body.rotation.y=0;p.body.position.y=0;p.setPosition(i?.55:-.55,i?-z:z,i?0:Math.PI);p.setPose(s.pose);for(let k of ['L','R'])p.parts[k].foot.position.y=0;});shuttle.position.copy(players[selected].getRacketCenter())
 }
 players.forEach((p,i)=>{p.label.visible=false;p.setSelected(i===(inspection?selected:e.h-1));for(let j=0;j<2;j++){let v=p.parts[j?'R':'L'].foot.getWorldPosition(V());feet[i][j].position.set(v.x,.022,v.z)}feet[i][2].position.copy(p.root.position).setY(.022)});
 shuttle.visible=status.ball;shuttle.scale.setScalar(status.zoom?2.05:1);ballShadow.visible=status.ball;ballShadow.position.set(shuttle.position.x,.026,shuttle.position.z);ballShadow.material.opacity=.52/(1+shuttle.position.y*.6);
 camera(now);ground.net.visible=status.net;stadium.arena.visible=status.arena;
 if(renderer.shadowMap.enabled&&now-lastShadow>=1000/profiles[quality].shadowHz){renderer.shadowMap.needsUpdate=true;lastShadow=now}
 renderer.render(scene,cam);draw(e,u);
 const end=!!rally.winner&&time>=series.at(-1).end;
 const invalid=liveMode&&liveState.invalid_reason&&time>=series.at(-1).end;
 const sk=[liveMode?liveState.session:game,ri,end,invalid||'',inspection,rally.score_before.join(':'),end?cachedPoint?.winner:''].join('|');
 if(sk!==scoreKey){
  scoreKey=sk;const v=rules.scoreboard(rally,end),score=v.score,point=v.point;
  for(let i=1;i<=2;i++){
   setClass('scoreRow'+i,'scored',!!point&&point.winner===i);
   setClass('serve'+i,'on',(point?point.next_server:v.server)===i&&!(point&&point.game_over));
  }
  write('score1',score[0]);write('score2',score[1]);
  hidden('point',(!point&&!invalid)||inspection);
  $('point').dataset.team=point?point.winner:'';
  write('point',invalid?'模型上限或搜索未解决 · 本局无效':point?'P'+point.winner+(point.game_over?' 获胜':' +1 分')+'　'+score.join(' : ')+' · '+(point.visual==='out'?'P'+point.loser+' 出界（示意）':'P'+point.winner+' 场内制胜（示意）'):'');
  hidden('verdictHint',!point||inspection);write('verdictHint',point?(point.game_over?'本局结束 · 比分已核对':'下一回合 P'+point.next_server+' 发球 · 比分已核对'):'');
  if(liveMode){renderRoundLog(end);hidden('reviewLink',!(end&&liveState.game_over&&liveState.archive&&!liveState.invalid_reason));liveButtons()}
 }
 if(refreshHud){
  write('elapsed',timeLabel(time)+' / '+timeLabel(duration));
  const progress=clamp(time/Math.max(.001,duration),0,1);
  $('seek').value=Math.round(progress*1000);$('seek').style.setProperty('--level',(100*progress).toFixed(1)+'%');
 }
 if(liveMode)liveButtons();
}
let seekMotion=null;
function tick(now){try{
 if(seekMotion){
  const m=seekMotion,q=clamp((now-m.at)/m.ms,0,1);
  time=q>=1?m.to:mix(m.from,m.to,smooth(q));dirty=true;
  if(q>=1)seekMotion=null;
 }
 if(playing&&liveMode){liveTick(now)}else if(playing){let dt=Math.min((now-frame)/1000,.15);time+=dt*rate;dirty=true;
 if(time>=duration){time=duration;if(loop){if(ri===games[game].rallies.length-1)play(false);else load(ri+1,0)}else play(false)}}
 frame=now;if(dirty||animCam)render(now);
 requestAnimationFrame(tick)
 }catch(err){$('error').hidden=false;$('error').textContent=err.message;console.error(err)}}
function play(v){seekMotion=null;if(v&&inspection)inspect(false);if(v&&time>=duration&&!liveMode)time=0;playing=v;frame=performance.now();$('play').textContent=v?'Ⅱ　暂停':liveMode?'▶　连续仿真':'▶　播放';$('play').setAttribute('aria-label',v?'暂停':'播放');box.classList.toggle('live',v);dirty=true;if(liveMode)liveButtons()}
function load(i,shot=0,t=0){scoreKey='';seekMotion=null;ri=i;prepare();time=shot===0&&t===0?0:series[shot].start+series[shot].sec*t;prev=-1;$('rally').value=i;dirty=true; $('back').disabled=i===0;$('next').disabled=i===games[game].rallies.length-1}
function fill(){ $('rally').innerHTML=games[game].rallies.map((r,i)=>'<option value="'+i+'">第 '+pad(i+1)+' 回合 · '+r.strokes.length+' 拍</option>').join('')}
function inspect(v){inspection=v;if(v)play(false);$('inspect').checked=v;document.body.classList.toggle('inspect',v);$('posebox').hidden=!v;prev=-1;dirty=true}
function step(n){
 if(liveMode&&n===1){advanceOne();return}
 if(liveMode&&busy)return;
 singleStop=null;
 const i=clamp((seekMotion?.i??index)+n,0,(liveMode?liveState.rally.strokes.length:series.length)-1);
 if(inspection)inspect(false);
 play(false);
 const to=series[i].start;
 if(matchMedia('(prefers-reduced-motion: reduce)').matches||Math.abs(to-time)<.02)time=to;
 else seekMotion={i,from:time,to,at:performance.now(),ms:clamp(365*Math.abs(to-time),230,465)};
 dirty=true;
}
$('game').onchange=e=>{game=+e.target.value;inspect(false);play(false);fill();load(0)};
$('rally').onchange=e=>{inspect(false);play(false);load(+e.target.value)};
$('play').onclick=()=>{if(busy&&!prefetching)return;singleStop=null;
 if(liveMode&&!playing&&!liveState.pending&&time>=liveLimit&&!liveState.game_over){beginNext(true);return}
 play(!playing)};$('back').onclick=()=>{inspect(false);load(Math.max(0,ri-1))};$('next').onclick=()=>{inspect(false);if(liveMode)beginNext();else load(Math.min(ri+1,games[game].rallies.length-1))};
$('minus').onclick=()=>step(-1);$('plus').onclick=()=>step(1);$('repeat').onclick=()=>{if(busy)return;time=0;if(liveMode)singleStop=liveLimit;play(true)};
$('seek').oninput=e=>{if(busy&&!prefetching)return;singleStop=null;inspect(false);play(false);time=duration*e.target.value/1000;dirty=true};
$('rate').onchange=e=>{rate=+e.target.value;$('rateLabel').textContent=rate+'×'};
$('loop').onchange=e=>loop=e.target.checked;
$('fs').onclick=()=>{if(document.fullscreenElement)document.exitFullscreen();else $('view').requestFullscreen?.().catch(()=>{})};
$('inspect').onchange=e=>inspect(e.target.checked);
document.querySelectorAll('[data-view]').forEach(b=>b.onclick=()=>cameraPreset(b.dataset.view));
document.querySelectorAll('[data-toggle]').forEach(b=>{let k=b.dataset.toggle;b.checked=status[k];b.onchange=()=>{status[k]=b.checked;if(k==='shadow')configureQuality(quality);if(k==='trail')$('path').parentElement.hidden=!b.checked;prev=-1;dirty=true}});
for(let k of ['player','pose','pos'])document.querySelectorAll('[data-'+k+']').forEach(b=>b.onclick=()=>{
 if(k==='player')selected=+b.dataset.player;else presets[selected][k]=b.dataset[k];
 check('player',selected);check('pose',presets[selected].pose);check('pos',presets[selected].pos);dirty=true;
});
$('reset').onclick=()=>{inspect(false);play(false);if(liveMode){cameraPreset('broadcast');return}game=0;$('game').value=0;fill();load(4,2,.31);cameraPreset('broadcast');selected=0;check('player',0);presets.forEach(p=>{p.pose='ready';p.pos='center'});check('pose','ready');check('pos','center');};
window.addEventListener('keydown',e=>{if(['INPUT','SELECT','BUTTON'].includes(e.target.tagName))return;if(e.code==='Space'){e.preventDefault();if(!busy||prefetching){singleStop=null;play(!playing)}}if(e.key==='ArrowRight')step(1);if(e.key==='ArrowLeft')step(-1)});
// Included inside the original rendering closure. The server owns match state.
let liveMode=false,liveState=null,busy=false,prefetching=false,singleStop=null,generation=0,failed=false,liveLimit=0;
const apiConfig=()=>({opponent:$('liveOpp').value, policy:$('policy').value, budget:+$('budget').value});
function setLink(text,kind='ok'){
 write('liveStatus',text);
 if($('liveStatus').dataset.kind!==kind)$('liveStatus').dataset.kind=kind;
}
function liveButtons(){
 const ended=liveMode&&liveState&&!liveState.pending,finished=ended&&time>=series.at(-1).end;
 const locked=liveMode&&!!liveState?.deployment;
 const k=[liveMode,!!liveState,busy,prefetching,playing,!!finished,!!liveState?.game_over,time>=liveLimit,locked].join('|');
 if(k===buttonKey)return;buttonKey=k;
 // State-mutating actions are disabled for a playing match; tactical settings remain adjustable.
 const block=busy||playing;
 disable('next',liveMode?block||!finished||liveState.game_over:false);
 disable('plus',liveMode&&(block||!liveState||finished&&liveState.game_over&&time>=liveLimit));
 disable('newMatch',block);disable('saveTrace',block||!liveState);
 disable('fast',block||!liveState||liveState.game_over);
 hidden('fast',!liveMode);
 disable('play',liveMode&&((busy&&!prefetching)||!liveState||finished&&liveState.game_over&&time>=liveLimit));
 disable('seed',block||locked);disable('profileMode',block||locked);
 for(const id of ['liveOpp','policy','budget'])disable(id,locked||(busy&&!prefetching));
 write('newMatch',locked?'新建自由对局':'新建对局');
 disable('source',block);disable('rally',liveMode);
 disable('seek',liveMode&&busy&&!prefetching);disable('minus',liveMode&&block);disable('repeat',liveMode&&block);
}
async function jsonRequest(url,data){
 const abort=new AbortController();
 const timer=setTimeout(()=>abort.abort(),data?.action==='finish'?180000:15000);
 try{
  const resp=await fetch(url,{method:data===undefined?'GET':'POST',headers:data===undefined?{}:{'Content-Type':'application/json'},body:data===undefined?undefined:JSON.stringify(data),cache:'no-store',signal:abort.signal});
  const obj=await resp.json();
  if(!resp.ok){let err=new Error(obj.error||('HTTP '+resp.status));err.code=resp.status;throw err}
  return obj;
 }finally{clearTimeout(timer)}
}
function configLabel(c){return (zh[c.opponent]||c.opponent)+'型 · '+(c.policy==='Adaptive'?'智能决策':c.policy==='Markov'?'马尔可夫':styleName(c.policy))}
function showServer(s,latency){
 const m=s.last;
 write('latency',m?m.compute_ms.toFixed(2)+' ms':'—');
 write('roundtrip',latency===undefined?'—':latency.toFixed(0)+' ms');
 write('runs',s.total_rollouts.toLocaleString('zh-CN'));
 write('counts',s.total_shots+' 拍已算 / '+s.searches+' 次搜索');
 write('historyStatus','第 '+s.rally.rally+' 回合 · '+configLabel(s.config));
 const d=s.deployment;
 hidden('reviewLink',!(s.game_over&&s.archive&&!s.invalid_reason&&time>=series.at(-1).end));
 $('reviewLink').href='/review/'+s.session;
 if(s.archive_error)$('configNote').textContent='保存失败 · 请手动导出记录';
 write('configNote',d?'部署参数已锁定 · 同一模型与搜索预算':'战术参数在下一次计算生效；识别方式与种子仅新建局生效。');
 if(s.archive_error)$('configNote').textContent='保存失败 · 请手动导出记录';
 hidden('deploymentBar',!d);
 hidden('roundLog',false);renderRoundLog(!!s.rally.winner&&time>=series.at(-1).end);
 if(d){
  $('deployModeTag').textContent=d.mode==='replay'?'原实验局复现':'新种子模拟';
  $('deployStrategy').textContent=configLabel(d.config);
  const r=d.selected_evidence;
  const qual={supported:'有统计支持',uncertain:'优势尚不确定',insufficient:'样本不足',single:'单策略',provisional:'暂定'};
  $('deployDetails').textContent='实验 '+(d.source==='reference'?'1,500 局基准':d.source.slice(0,8))+' · 配对 n='+d.common_n+' · 策略胜率 '+pct(r.win_rate)+' · '+(qual[d.quality]||d.quality)+' · Seed '+s.seed+' · P'+s.initial_server+' 首发 · MC '+s.config.budget+' · 模型 '+s.kernel_sha256.slice(0,10);
  const back='/advisor?source='+encodeURIComponent(d.source);
  $('deployBack').href=back;$('backAdvisor').href=back;
  const audit=s.replay_audit;
  $('deployAudit').dataset.status=audit?.status||'';
  $('deployAudit').textContent=(s.invalid_reason?'无效局 · '+(s.invalid_reason==='rally_cap'?'超过回合上限':'搜索未解决'):audit?.status==='matched'?'复现一致 · 8项核对通过':audit?.status==='mismatch'?'复现不一致 · 请导出核查':audit?.status==='pending'?'待核对完整单局':'独立模拟')+(s.archive?' · 已保存':s.archive_error?' · 保存失败':'');
 }else{$('backAdvisor').href='/advisor';}

}
let logKey='';
function renderRoundLog(landed){
 const s=liveState;if(!s)return;
 const log=s.round_log.filter(r=>r.rally<s.rally.rally||(landed&&r.rally===s.rally.rally));
 const key=s.session+'|'+log.length;
 if(logKey===key)return;logKey=key;
 $('completedCount').textContent=log.length;
 $('roundLogBody').innerHTML=log.map(r=>'<tr><td>'+r.rally+'</td><td>P'+r.winner+'</td><td>'+r.score.join(':')+'</td><td>'+r.strokes+'</td><td>'+r.searches+'</td></tr>').join('')||'<tr><td colspan="5">等待第一个回合结束</td></tr>';
}
function installState(s,resetTime=false){
 const prior=liveState;
 const append=!resetTime&&prior&&prior.session===s.session&&prior.rally.rally===s.rally.rally&&s.rally.strokes.length===prior.rally.strokes.length+1&&prior.pending;
 const keep=append?prior.rally.strokes.length:0;
 liveState=s;ri=s.rally.rally-1;
 const rtext='第 '+pad(s.rally.rally)+' 回合';
 if($('rally').options[0]?.textContent!==rtext)$('rally').innerHTML='<option>'+rtext+'</option>';
 if(s.rally.strokes.length){
  prepare(keep);
  if(resetTime)time=0;else time=clamp(time,0,duration);
  if(!append)prev=-1;
  dirty=true;
 }
 liveButtons();
}
let detailPending=null;
$('liveDetailBody').closest('details').addEventListener('toggle',()=>{if($('liveDetailBody').closest('details').open&&detailPending)detailPending()});
function showLiveDecision(e){
 const el=$('decisionDetail'),s=e.s,d=s.decision,proof=s.decision_evidence;
 if(!liveMode||inspection){el.hidden=true;$('onlineProfile').hidden=true;return}
 el.hidden=false;
 const prof=$('onlineProfile'),b=s.style_belief;
 prof.hidden=false;
 const infer=s.opponent_model==='infer';
 $('profileCount').textContent=infer?(s.observations+' 次应答观测'):'已知风格';
 $('profileBars').innerHTML=(infer?Object.entries(b):[['Balanced',+(s.config.opponent==='Balanced')],['Attack',+(s.config.opponent==='Attack')],['Control',+(s.config.opponent==='Control')]]).map(([k,v])=>'<div class="item"><span>'+zh[k]+'</span><div><i style="width:'+100*v+'%;background:#47ded5"></i></div><b>'+pct(v)+'</b></div>').join('');
 $('profileText').textContent=infer?'P1 根据已执行的 P2 球路更新概率。后续预测与 MC 搜索共享此估计；上方设置仅控制 P2 的模拟风格。':'AI 已知设定的对手风格，适用于原科研对照复现。';
 const p=s.perception,observed=s.observed_opponent;
 const phase={serve:'发球',early:'前四拍',middle:'中段',extended:'多拍相持'};
 $('perception').textContent=p?'状态 '+s.state+' · '+phase[p.phase]+' · P2 场景 '+zh[p.opponent]+'型 · 训练 n='+s.training_support:'';
 $('liveDecisionTitle').textContent=s.outcome==='continue'?'下一拍 · P'+s.next_hitter:'本拍模型终止';
 $('liveDecisionText').textContent=s.outcome==='invalid'?'模型上限或搜索未解决 · 本局无效，不计分':s.outcome!=='continue'?(s.outcome+' 获得本分（落地时加 1）'):
 d?'AI 选择 '+styleName(d.selected_strategy)+' · '+pct(d.candidate_win_probability[d.selected_strategy]):
 s.opponent_prediction?'对手预测 '+zh[sort(s.opponent_prediction)[0][0]]+' '+pct(sort(s.opponent_prediction)[0][1]):'固定战术 '+(s.fixed_policy==='Markov'?'马尔可夫':styleName(s.fixed_policy||'Balanced'));
 $('liveSample').textContent=s.sampled_next_type?'模型采样 '+zh[s.sampled_next_type]+(s.telemetry?.rollouts?'　·　'+s.telemetry.rollouts.toLocaleString()+' 次 MC':''):s.outcome==='invalid'?'不将未结束回合计为胜负':'结束概率 '+pct(s.terminal_probabilities[s.outcome==='P1'?'p1_win':'p2_win']);
 const gap=x=>(x>=0?'+':'')+(x*100).toFixed(2)+' pp';
 const iv=x=>pct(x[0])+'–'+pct(x[1]);
 let obs=observed?'<div>P2 已执行 '+zh[observed.actual]+' · 上一拍预测概率 '+pct(observed.probability)+'</div>':'';
 $('liveEvidence').innerHTML=obs+(proof?'<div>相对进攻锚策略 '+gap(proof.gain)+' · '+d.post_states+' 后继状态 × '+d.planning_budget_per_post_state+'</div><div class="warn">'+(proof.supported_advantage?'MC区间支持领先':'MC差值区间未排除并列')+'；按战术分布采样，并非必打最高概率球。</div>':s.fixed_policy?'<div>固定策略 · 本拍无 MC 搜索</div>':s.opponent_prediction?'<div>RF 与 Markov 融合 + '+(infer?'在线风格估计':'已知风格权重')+'</div>':'');
 detailPending=()=>{
 const ranking=proof?'<h4>九种战术 · 同一次搜索结果</h4>'+proof.candidates.map(x=>'<div class="ev-row '+(x.strategy===d.selected_strategy?'chosen':'')+'"><span>'+styleName(x.strategy)+(x.strategy===d.selected_strategy?' · 选中':'')+'</span><b>'+pct(x.score)+'</b><small>近似区间 '+iv(x.interval)+'</small></div>').join('')+'<p>相对进攻差值区间 '+gap(proof.gain_interval[0])+' 至 '+gap(proof.gain_interval[1])+'；延续策略固定进攻，区间仅反映MC采样误差。</p><h4>支持动作 · 实际MC采样</h4>'+proof.actions.map(a=>'<div class="ev-row"><span>'+zh[a.technique]+' · 采样 '+a.resolved+'/'+a.attempted+'</span><b>'+pct(a.estimate)+'</b><small>模拟获胜 '+a.wins+' · 选中分布 '+pct(a.executed_probability)+'</small></div>').join(''):'';
 const blendTable=s.baseline_hybrid_next?'<h4>模型概率分解（继续条件下）</h4><div class="blendgrid blendhead"><span>技术</span><span>RF</span><span>Markov</span><span>融合</span></div>'+Object.keys(s.baseline_hybrid_next).map(k=>'<div class="blendgrid"><span>'+zh[k]+'</span><span>'+pct(s.rf_next_raw[k])+'</span><span>'+pct(s.markov_next[k])+'</span><span>'+pct(s.baseline_hybrid_next[k])+'</span></div>').join(''):'';
 const table=(dist,cls='')=>Object.entries(dist||{}).sort((a,b)=>b[1]-a[1]).map(([k,v])=>'<div class="miniline '+cls+'"><span>'+styleName(k)+'</span><b>'+pct(v)+'</b></div>').join('');
 $('liveDetailBody').innerHTML='<div class="smallmeta">'+s.state+' · 训练支持 '+s.training_support+' · '+configLabel(s.config)+'</div>'+
  (proof?ranking:d?'<h4>九种候选战术 · P1 回合收益</h4>'+table(d.candidate_win_probability):'')+
  (s.opponent_prediction?'<h4>P2 下一拍 AI 预测（继续条件下）</h4>'+table(s.opponent_prediction):'')+(s.executed_next_distribution?'<h4>'+(s.opponent_prediction?'P2 场景实际采样分布（实验真值）':'P1 执行技术分布')+'</h4>'+table(s.executed_next_distribution):'')+blendTable+
  '<h4>当前拍终止分布</h4><div class="miniline"><span>回合继续</span><b>'+pct(s.terminal_probabilities.continue)+'</b></div><div class="miniline"><span>P1 得分</span><b>'+pct(s.terminal_probabilities.p1_win)+'</b></div><div class="miniline"><span>P2 得分</span><b>'+pct(s.terminal_probabilities.p2_win)+'</b></div>';
 };
 if($('liveDetailBody').closest('details').open)detailPending();
}
// At most one lookahead request. The server still commits exactly one stroke per revision; the displayed stroke advances by animation time.
async function nextRequest(action, opts={}){
 if(busy||!liveMode||!liveState)return false;
 const token=generation, old=liveState, before=performance.now();
 busy=true;prefetching=!!opts.prefetch;failed=false;
 if(prefetching){perf.prefetches++;}else{setLink(action==='next'?'准备下一回合':'AI 正在计算','busy');}
 liveButtons();
 try{
  let s=await jsonRequest('/api/match/'+old.session,{revision:old.revision,action,config:apiConfig()});
  if(token!==generation)return false;
  if(action==='next'){
   // A new rally initially contains only the serve draft. Compute one stroke before displaying it.
   s=await jsonRequest('/api/match/'+s.session,{revision:s.revision,action:'step',config:apiConfig()});
   if(token!==generation)return false;
   installState(s,true);
  }else{
   const wasAtBoundary=opts.boundary;
   installState(s,false);
   if(wasAtBoundary)time=series[s.rally.strokes.length-1].start;
  }
  lastRTT=performance.now()-before;
  if(prefetching){
   if(lateSince!==null){perf.lateWaitMs+=performance.now()-lateSince;lateSince=null}else perf.requestsReady++;
  }
  showServer(s,lastRTT);setLink('本地引擎已连接');dirty=true;
  return true;
 }catch(err){
  failed=true;playing=false;box.classList.remove('live');$('play').textContent='▶　继续仿真';
  // A response might be lost after the server commits. Recover only via GET, never repeat a stale step.
  try{
   let s=await jsonRequest('/api/match/'+old.session);
   if(s.rally.strokes.length===0&&s.pending)s=await jsonRequest('/api/match/'+s.session,{revision:s.revision,action:'step',config:apiConfig()});
   if(token===generation&&s.rally.strokes.length){
    installState(s,s.rally.rally!==old.rally.rally);
    showServer(s);setLink('状态已恢复 · 点击继续','warn');
   }else throw Error('no playable stroke');
  }catch{setLink('连接中断 · 检查后端后重开','warn')}
  return false;
 }finally{
  const wasPrefetch=prefetching;busy=false;prefetching=false;
  if(!wasPrefetch)frame=performance.now();
  if(lateSince!==null){perf.lateWaitMs+=performance.now()-lateSince;lateSince=null}
  liveButtons();dirty=true;
 }
}
async function newMatch(join=null){
 if(busy)return;
 const seed=Number($('seed').value);
 if(!Number.isInteger(seed)||seed<0||seed>4294967295){setLink('请输入有效整数种子','warn');return}
 generation++;const token=generation;
 play(false);if(inspection)inspect(false);
 singleStop=null;failed=false;busy=true;setLink('正在启动新对局','busy');liveButtons();
 const before=performance.now();
 try{
  let s=join?await jsonRequest('/api/match/'+encodeURIComponent(join)):await jsonRequest('/api/match',{seed,config:apiConfig(),opponent_model:$('profileMode').value});
  if(!join){history.replaceState(null,'','/');}
  $('profileMode').value=s.opponent_model||'known';$('seed').value=s.seed;$('liveOpp').value=s.config.opponent;$('policy').value=s.config.policy;$('budget').value=s.config.budget;
  if(s.kernel_sha256!==window.MATCH.kernel_sha256){setLink('模型版本不一致 · 重启本地服务器','warn');return}
  if(!s.rally.strokes.length&&s.pending)s=await jsonRequest('/api/match/'+s.session,{revision:s.revision,action:'step',config:apiConfig()});
  if(token!==generation)return;
  liveMode=true;
  installState(s,true);showServer(s,performance.now()-before);setLink('本地引擎已连接');
  $('scoreTitle').textContent='SHUTTLELAB  /  LIVE AI';
  $('liveBar').hidden=false;$('liveMetrics').hidden=false;$('historyTools').hidden=true;
  $('source').value='live';$('back').hidden=true;$('next').hidden=false;$('next').textContent='下一回合';$('reset').textContent='重置视图';
  $('plus').textContent='推进一拍';$('repeat').textContent='复看已生成';$('play').textContent='▶　连续仿真';
  $('footNote').textContent='连续逐拍计算 · 提前计算下一拍 · 界内/出界按模型示意';
  $('loop').checked=false;loop=false;
  prev=-1;dirty=true;
 }catch(err){
  setLink(join?'部署会话不存在或连接中断 · 返回决策中心重新部署':'启动失败 · 请运行 lab_server.py','warn');
  console.warn('Local server unavailable:',err.message);
 }finally{busy=false;frame=performance.now();liveButtons();}
}
function historyMode(){
 if(busy)return;
 generation++;play(false);if(inspection)inspect(false);singleStop=null;liveMode=false;failed=false;
 $('onlineProfile').hidden=true;$('reviewLink').hidden=true;$('roundLog').hidden=true;$('deploymentBar').hidden=true;$('liveBar').hidden=true;$('liveMetrics').hidden=true;$('decisionDetail').hidden=true;$('historyTools').hidden=false;
 $('source').value='history';$('scoreTitle').textContent='SHUTTLELAB  /  REPLAY';
 $('back').hidden=false;$('next').textContent='›';$('reset').textContent='重置视图与回合';$('plus').textContent='下一拍';$('repeat').textContent='重播';
 $('footNote').textContent='阶段三A 模拟记录 · 球路、步法及速度为动画示意 · 热区按训练样本估算';
 $('rally').disabled=false;$('plus').disabled=false;$('play').disabled=false;$('seek').disabled=false;$('minus').disabled=false;$('repeat').disabled=false;
 game=0;$('game').value=0;fill();load(4,2,.31);
 $('play').textContent='▶　播放';$('newMatch').disabled=false;dirty=true;
}
function advanceOne(){
 if(busy||!liveState||playing)return;
 if(inspection)inspect(false);
 const n=liveState.rally.strokes.length;
 if(time<liveLimit-1e-4){
  // From a review position, replay just the current committed stroke.
  const i=Math.min(n-1,Math.max(0,series.findLastIndex(e=>time>=e.start)));
  singleStop=Math.min(series[i].end,liveLimit);
  if(singleStop-time<1e-4&&i<n-1)singleStop=Math.min(series[i+1].end,liveLimit);
  if(!liveState.pending&&i===n-1)singleStop=liveLimit;
  play(true);return;
 }
 if(!liveState.pending){
  if(!liveState.game_over)beginNext(false,true);
  return;
 }
 nextRequest('step',{boundary:true}).then(ok=>{if(ok){singleStop=liveLimit;play(true)}});
}
async function beginNext(auto=false,one=false){
 if(busy||!liveState||liveState.pending||liveState.game_over)return;
 play(false);singleStop=null;
 if(await nextRequest('next')){
  if(one)singleStop=liveLimit;
  if(auto||one)play(true);
 }
}
function liveTick(now){
 if(busy&&!prefetching)return;
 const inc=Math.min(Math.max(0,(now-frame)/1000),.15)*rate;
 const old=time;time=Math.min(time+inc,liveLimit);if(time!==old)dirty=true;
 if(singleStop!==null&&time>=singleStop-1e-6){
  time=singleStop;singleStop=null;play(false);return;
 }
 // The current flight already targets the known draft contact. Calculate the draft early,
 // without restarting the clock. New geometry begins at its pre-existing contact time.
 if(liveState.pending&&singleStop===null&&!busy){
  const tail=series[liveState.rally.strokes.length-1];
  const lead=rate*clamp(.24+2*lastRTT/1000,.35,.85);
  if(time>=tail.start+.12*tail.sec&&liveLimit-time<=lead){
   nextRequest('step',{prefetch:true}).then(ok=>{if(!ok)play(false)});
  }
 }
 if(time<liveLimit-1e-6)return;
 if(liveState.pending){
  if(!busy){nextRequest('step',{prefetch:true}).then(ok=>{if(!ok)play(false)})}
  if(busy&&lateSince===null){lateSince=now;perf.lateWaits++}
 }else if(loop&&!liveState.game_over){render(now);beginNext(true)}
 else play(false);
}


$('quality').value=quality;configureQuality(quality);
$('quality').onchange=e=>configureQuality(e.target.value);
fill();load(4,2,.31);check('view',mode);play(false);render(performance.now());requestAnimationFrame(tick);
$('source').onchange=e=>{
 if(e.target.value==='history')historyMode();
 else{ $('liveBar').hidden=false;newMatch(new URLSearchParams(location.search).get('session')); }
};
$('newMatch').onclick=()=>newMatch();
$('fast').onclick=async()=>{
 if(busy||!liveState||!confirm('按当前配置继续逐拍计算至终局，跳过剩余动画并打开分析。继续吗？'))return;
 play(false);singleStop=null;busy=true;liveButtons();setLink('正在计算剩余回合…','busy');
 try{
  let s=await jsonRequest('/api/match/'+liveState.session,{action:'finish',revision:liveState.revision,config:apiConfig()});
  installState(s,true);showServer(s);time=duration;dirty=true;
  if(s.archive&&!s.invalid_reason)location.href='/review/'+s.session;
  else setLink(s.invalid_reason?'本局无效':'请导出记录后手动导入','warn');
 }catch(err){setLink('请刷新会话或在首页检查归档','warn')}
 finally{busy=false;liveButtons()}
};
$('saveTrace').onclick=()=>{if(liveState)location.href='/api/match/'+liveState.session+'/export'};
$('liveBar').hidden=false;
if(location.protocol==='file:'){
 setLink('离线模式 · 实时联动需启动本地服务器','warn');$('source').value='history';$('liveBar').hidden=true;
}else if(new URLSearchParams(location.search).has('review')){
 const args=new URLSearchParams(location.search),id=args.get('review');
 document.body.classList.add('archive');historyMode();$('liveBar').hidden=true;
 $('reviewLink').hidden=false;$('reviewLink').href='/review/'+encodeURIComponent(id);
 $('scoreTitle').textContent='SHUTTLELAB / REVIEW';
 $('footNote').textContent='归档回放 · 不重新采样 · 球路为示意';
 $('reset').onclick=()=>{inspect(false);play(false);load(ri);cameraPreset('broadcast')};
 $('view').style.visibility='hidden';
 jsonRequest('/api/review/'+encodeURIComponent(id)+'/animation').then(v=>{
  games.push(v);game=games.length-1;fill();const r=clamp((parseInt(args.get('r'))||1)-1,0,v.rallies.length-1);
  const j=clamp((parseInt(args.get('j'))||1)-1,0,v.rallies[r].strokes.length-1);
  load(r,j);$('view').style.visibility='visible';$('reviewLink').href+='#r'+(r+1)+'s'+(j+1);
 }).catch(()=>{$('footNote').textContent='归档无法读取，请返回首页。'});
}else{
 $('source').value='live';
 newMatch(new URLSearchParams(location.search).get('session'));
}

window.lab={W,cam,renderer,camera,load,prepare,render,place,contact,inspect,get data(){return {series,game,ri,index,time,duration,playing,mode,liveMode,liveState,busy,prefetching,singleStop,perf:{...perf},quality}},jump(t){seekMotion=null;time=t;index=Math.max(0,series.findLastIndex(e=>t>=e.start));dirty=true},switchGame(g){game=g;fill();load(0)}};
})();
