(()=>{
'use strict';
const T=THREE,{V,POSES,clamp,deg,makeWorld,basic,sr,mesh,canvas2d,tex}=ShuttleArena;
const $=id=>document.getElementById(id),box=$('stage'),canvas=$('court'),ctx=$('overlay').getContext('2d');
const {games,zones}=window.MATCH;
const zh={NET:'网前球',LIFT:'挑球',CLEAR:'高远球',ATTACK:'攻击球',DROP:'吊球',DRIVE:'平抽',SERVE:'发球',Balanced:'均衡',Control:'控制',Attack:'进攻'};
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
function prepare(){
 rally=games[game].rallies[ri];strokes=rally.strokes;let start=.65;
 series=strokes.map((s,i)=>{
  const before=strokes[i-1],h=s.hitter,side=h===1?1:-1;
  const distribution=before?.executed_next_distribution||{SERVE:1};
  const zone=Number(s.sampled_metadata.zone),freq=heat(distribution),best=freq.indexOf(Math.max(...freq))+1;
  const area=Z.includes(zone)?zone:zones[s.type].indexOf(Math.max(...zones[s.type]))+1;
  const z=zonePos(area,h);
  let root=i?zonePos(Z.includes(before.sampled_metadata.zone)?before.sampled_metadata.zone:seriesZone(before.type),3-h):V(.63*side*(rally.score_before[h-1]%2?-1:1),0,side*2.78);
  let high=['ATTACK','CLEAR','DROP'].includes(s.type);
  if(i){root.z=side*clamp(Math.abs(root.z)+.62,high?3.05:1.58,s.type==='NET'?2.55:6.17);root.x=clamp(root.x+side*.38,-2.10,2.10);}
  let a=contact(s.type,h,root);if(s.type==='ATTACK')a.y+=.175;
  return {s,i,h,side,root,a,zone,area,z,distribution,freq,best,decision:before?.decision,forecast:before?.opponent_prediction};
 });
 series.forEach((e,i)=>{
  let nx=series[i+1];e.b=nx?nx.a.clone():e.z.clone().setY(.035);
  e.path=flight(e.a,e.b,e.s.type);e.start=start;
  let dist=e.a.distanceTo(e.b);
  let sec={SERVE:1.08,ATTACK:.72,NET:.68,DRIVE:.76,CLEAR:1.36,LIFT:1.36,DROP:.98}[e.s.type];
  if(e.s.type==='SERVE'&&Math.abs(e.b.z)>4)sec=1.26;
  e.sec=Math.max(sec,dist/16);
  if(nx&&i>=1)e.sec=Math.max(e.sec,nx.root.distanceTo(series[i-1].root)/5.0-series[i-1].sec+.23);
  e.end=start+=e.sec;
  let chosen=sort(e.distribution)[0][0];e.alternative=flight(e.a,zonePos(e.best,e.h).setY(.035),chosen);
 });
 duration=start+.9;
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
 // Frame both court and shuttle. The smooth upper envelope anticipates an upcoming high clear.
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
 if(!inspection)for(let i=Math.max(0,index-1);i<=Math.min(index+1,series.length-1);i++){
  let e=series[i],q=smooth(1-Math.max(0,e.start-time,time-e.end)/.55);
  if(q>0)for(let j=0;j<=20;j++)include(e.path(j/20),q);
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
function size(){w=Math.max(1,box.clientWidth);h=Math.max(1,box.clientHeight);dpr=Math.min(devicePixelRatio||1,1.55);renderer.setPixelRatio(dpr);renderer.setSize(w,h,false);ctx.canvas.width=w*dpr;ctx.canvas.height=h*dpr;ctx.setTransform(dpr,0,0,dpr,0,0);dirty=true}
new ResizeObserver(size).observe(box);size();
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
 const route=(path,lo=0,hi=1,n=60)=>Array.from({length:n+1},(_,j)=>project(path(mix(lo,hi,j/n))));
 if(!close&&status.guide&&e.decision){
  const pts=route(e.alternative),t=pts[60],s=pts[56],ang=Math.atan2(t[1]-s[1],t[0]-s[0]);
  const gold='#ffe397c9';
  line(pts,'#ffdf85a6',1.25,[4,6]);
  line([[t[0]-8*Math.cos(ang-.52),t[1]-8*Math.sin(ang-.52)],t,[t[0]-8*Math.cos(ang+.52),t[1]-8*Math.sin(ang+.52)]],gold,1.45);
  floorRing(e.alternative(1),.19,gold);
 }
 if(!close&&status.trail){
  line(route(e.path,u,1),c+'43',1.15);
  if(u>0){
   const run=route(e.path,0,u);
   line(run,'#04253755',3.6);line(run,c,2.1);
   ctx.save();ctx.shadowColor=c;ctx.shadowBlur=6;
   for(let j=0;j<18;j++){
    let b=Math.max(0,u-(18-j)*.011),l=Math.max(0,u-(17-j)*.011);
    ctx.globalAlpha=(j+1)*.041;line([project(e.path(b)),project(e.path(l))],c,2+j*.235)
   }
   ctx.restore();
  }
  const foot=e.b.clone().setY(.045);
  floorRing(foot,.19+.055*u,'#fff8dbca',1.5);
  line([project(foot),dest],'#ffffff71',1,[2,4]);
 }
 if(status.ball&&pos[2]<1){
  let [x,y]=pos;ctx.save();ctx.shadowColor=c;ctx.shadowBlur=12;dot(x,y,status.zoom?4.3:2.4,'#fffde8');ctx.restore();
 }
 const dt=time-e.start;
 if(status.fx&&dt>=0&&dt<.21&&a[2]<1){
  const q=dt/.21,fade=1-q;
  ctx.save();ctx.globalAlpha=fade;
  let glow=ctx.createRadialGradient(a[0],a[1],0,a[0],a[1],28);
  glow.addColorStop(0,'#fffffa');glow.addColorStop(.25,c+'9b');glow.addColorStop(1,c+'00');dot(a[0],a[1],28,glow);
  ctx.strokeStyle='#fff9d7';ctx.lineWidth=1.7;ctx.beginPath();ctx.arc(a[0],a[1],5+q*26,0,Math.PI*2);ctx.stroke();
  for(let j=0;j<6;j++){let an=j*Math.PI/3+.27;line([8+q*19,16+q*20].map(r=>[a[0]+Math.cos(an)*r,a[1]+Math.sin(an)*r]),'#fffde5',1.4)}
  if(!full&&w>560&&status.labels&&(!close||selected===e.h-1)){
   const km=Math.round(3.6*e.path(.001).distanceTo(e.a)/(.001*e.sec));
   ctx.globalAlpha=Math.min(1,fade*3);
   tag(a[0]+(a[0]<w/2?62:-62),a[1]-29-6*q,'出拍 ≈ '+km+' km/h','#fff3c7',true);
  }
  ctx.restore();
 }
 if(!close&&status.fx&&time>=e.end){
  const q=clamp((time-e.end)/.9,0,1);
  ctx.save();ctx.globalAlpha=1-q*.9;
  floorRing(e.b,.18+.66*Math.sqrt(q),'#ffd073',2.2);
  floorRing(e.b,.12+.43*q,'#fff9d9',1.7);
  ctx.restore();floorRing(e.b,.22,'#ffcd73',2.3);dot(dest[0],dest[1],3.5,'#fffbe8');
 }
 if(!close&&status.labels&&!full)players.forEach((p,i)=>{const [x,y]=project(p.root.position.clone().add(V(0,1.06,0)));tag(x+(x>w*.56?-1:1)*(mode==='top'?36:44),y,'P'+(i+1),team[i],true)});
}
function panel(e){
 let s=e.s,who=e.h-1,dec=e.decision;
 $('type').textContent=zh[s.type];$('type').style.color=colors[s.type];$('who').textContent='P'+e.h+'  /  第 '+(index+1)+' 拍';
 $('num').textContent=pad(index+1)+' / '+pad(strokes.length);$('shot').textContent='第 '+(index+1)+' 拍 · '+zh[s.type];
 $('action').textContent=dec?styleName(dec.selected_strategy):e.forecast?'对手动作预测':'发球起始';
 $('hint').textContent=dec?'P1 战术选择 · 预计本回合得分率':e.forecast?'P2 击球分布 · 条件于回合继续':'发球方由模型中的上一分决定';
 $('list').innerHTML=sort(dec?.candidate_win_probability||e.forecast||{SERVE:1}).slice(0,3).map(([k,v],j)=>'<div class="item"><span>'+styleName(k)+'</span><div><i style="width:'+100*v+'%;background:'+(j?'#536d81':dec?'#ffdc79':'#47ded5')+'"></i></div><b>'+pct(v)+'</b></div>').join('');
 $('zone').textContent='最高区域频率 '+pct(Math.max(...e.freq));$('model').textContent=dec?'AI 已选策':e.forecast?'AI 预测':'开始回合';
 $('path').style.color=colors[s.type];
 $('playedText').textContent='执行 · '+zh[s.type];
 $('guideText').textContent=dec?'推荐 · '+styleName(dec.selected_strategy):'';
 $('who').parentElement.style.borderColor=team[who];$('rec').hidden=!dec||!status.guide;
 $('legend').hidden=!status.trail&&(!dec||!status.guide);$('compare').textContent=dec?'打出'+zh[s.type]+'的采样概率为 '+pct(e.distribution[s.type])+'。战术会改变各类技术的使用概率。':e.forecast?'模型预测中，'+zh[sort(e.forecast)[0][0]]+'的概率最高。本拍对手打出'+zh[s.type]+'。':'进入下一拍后查看模型预测和战术选择。';
 $('heatmap').innerHTML=Z.map(z=>'<span style="background:rgba(45,208,181,'+(.06+.47*e.freq[z-1]/Math.max(...e.freq))+')">'+pct(e.freq[z-1])+'</span>').join('');
 $('heatSide').textContent='落点热区 · P'+(3-e.h)+' 半场';
 $('summary').textContent='模拟回合 '+pad(ri+1)+'  /  '+strokes.length+' 拍';
}
function render(now){
 dirty=false;let idx=series.findLastIndex(e=>time>=e.start);index=Math.max(0,idx);let e=series[index],u=clamp((time-e.start)/e.sec,0,1);
 if(prev!==index){panel(e);prev=index;}
 if(!inspection){players.forEach((p,i)=>place(p,i+1,time));shuttle.position.copy(e.path(u));const vel=e.path(Math.min(u+.001,1)).sub(e.path(Math.max(u-.001,0)));shuttle.quaternion.setFromUnitVectors(V(0,-1,0),vel.clone().normalize());
 $('speed').textContent=Math.round(3.6*vel.length()/((Math.min(u+.001,1)-Math.max(u-.001,0))*e.sec))+' km/h';
 if(time<e.start||time>e.end)$('speed').textContent='—';
 }else{
  players.forEach((p,i)=>{const s=presets[i],z=[3.4,1.53,5.55][['center','front','rear'].indexOf(s.pos)];p.body.rotation.y=0;p.body.position.y=0;p.setPosition(i?.55:-.55,i?-z:z,i?0:Math.PI);p.setPose(s.pose);for(let k of ['L','R'])p.parts[k].foot.position.y=0;});shuttle.position.copy(players[selected].getRacketCenter())
 }
 players.forEach((p,i)=>{p.label.visible=false;p.setSelected(i===(inspection?selected:e.h-1));for(let j=0;j<2;j++){let v=p.parts[j?'R':'L'].foot.getWorldPosition(V());feet[i][j].position.set(v.x,.022,v.z)}feet[i][2].position.copy(p.root.position).setY(.022)});
 shuttle.visible=status.ball;shuttle.scale.setScalar(status.zoom?2.05:1);ballShadow.visible=status.ball;ballShadow.position.set(shuttle.position.x,.026,shuttle.position.z);ballShadow.material.opacity=.52/(1+shuttle.position.y*.6);
 camera(now);ground.net.visible=status.net;stadium.arena.visible=status.arena;
 renderer.render(scene,cam);draw(e,u);
 const end=time>=series.at(-1).end;let score=end?rally.score_after:rally.score_before;
 $('score1').textContent=score[0];$('score2').textContent=score[1];$('elapsed').textContent=timeLabel(time)+' / '+timeLabel(duration);$('seek').value=time/duration*1000;$('seek').style.setProperty('--level',time/duration*100+'%');
 $('point').hidden=!end||inspection;$('point').textContent='P'+rally.winner+' 得分　'+score.join('  :  ');
}
let seekMotion=null;
function tick(now){try{
 if(seekMotion){
  const m=seekMotion,q=clamp((now-m.at)/m.ms,0,1);
  time=q>=1?m.to:mix(m.from,m.to,smooth(q));dirty=true;
  if(q>=1)seekMotion=null;
 }
 if(playing){let dt=Math.min((now-frame)/1000,.15);time+=dt*rate;dirty=true;
 if(time>=duration){time=duration;if(loop){if(ri===games[game].rallies.length-1)play(false);else load(ri+1,0)}else play(false)}}
 frame=now;if(dirty||animCam)render(now);
 requestAnimationFrame(tick)
 }catch(err){$('error').hidden=false;$('error').textContent=err.message;console.error(err)}}
function play(v){seekMotion=null;if(v&&inspection)inspect(false);if(v&&time>=duration)time=0;playing=v;frame=performance.now();$('play').textContent=v?'Ⅱ　暂停':'▶　播放';$('play').setAttribute('aria-label',v?'暂停':'播放');box.classList.toggle('live',v);dirty=true}
function load(i,shot=0,t=0){seekMotion=null;ri=i;prepare();time=shot===0&&t===0?0:series[shot].start+series[shot].sec*t;prev=-1;$('rally').value=i;dirty=true; $('back').disabled=i===0;$('next').disabled=i===games[game].rallies.length-1}
function fill(){ $('rally').innerHTML=games[game].rallies.map((r,i)=>'<option value="'+i+'">第 '+pad(i+1)+' 回合 · '+r.strokes.length+' 拍</option>').join('')}
function inspect(v){inspection=v;if(v)play(false);$('inspect').checked=v;document.body.classList.toggle('inspect',v);$('posebox').hidden=!v;prev=-1;dirty=true}
function step(n){
 const i=clamp((seekMotion?.i??index)+n,0,series.length-1);
 if(inspection)inspect(false);
 play(false);
 const to=series[i].start;
 if(matchMedia('(prefers-reduced-motion: reduce)').matches||Math.abs(to-time)<.02)time=to;
 else seekMotion={i,from:time,to,at:performance.now(),ms:clamp(365*Math.abs(to-time),230,465)};
 dirty=true;
}
$('game').onchange=e=>{game=+e.target.value;inspect(false);play(false);fill();load(0)};
$('rally').onchange=e=>{inspect(false);play(false);load(+e.target.value)};
$('play').onclick=()=>play(!playing);$('back').onclick=()=>{inspect(false);load(Math.max(0,ri-1))};$('next').onclick=()=>{inspect(false);load(Math.min(ri+1,games[game].rallies.length-1))};
$('minus').onclick=()=>step(-1);$('plus').onclick=()=>step(1);$('repeat').onclick=()=>{time=0;play(true)};
$('seek').oninput=e=>{inspect(false);play(false);time=duration*e.target.value/1000;dirty=true};
$('rate').onchange=e=>{rate=+e.target.value;$('rateLabel').textContent=rate+'×'};
$('loop').onchange=e=>loop=e.target.checked;
$('fs').onclick=()=>{if(document.fullscreenElement)document.exitFullscreen();else $('view').requestFullscreen?.().catch(()=>{})};
$('inspect').onchange=e=>inspect(e.target.checked);
document.querySelectorAll('[data-view]').forEach(b=>b.onclick=()=>cameraPreset(b.dataset.view));
document.querySelectorAll('[data-toggle]').forEach(b=>{let k=b.dataset.toggle;b.checked=status[k];b.onchange=()=>{status[k]=b.checked;if(k==='shadow'){renderer.shadowMap.enabled=b.checked;W.key.castShadow=b.checked;scene.traverse(o=>{if(o.material)o.material.needsUpdate=true})}if(k==='trail')$('path').parentElement.hidden=!b.checked;prev=-1;dirty=true}});
for(let k of ['player','pose','pos'])document.querySelectorAll('[data-'+k+']').forEach(b=>b.onclick=()=>{
 if(k==='player')selected=+b.dataset.player;else presets[selected][k]=b.dataset[k];
 check('player',selected);check('pose',presets[selected].pose);check('pos',presets[selected].pos);dirty=true;
});
$('reset').onclick=()=>{inspect(false);play(false);game=0;$('game').value=0;fill();load(4,2,.31);cameraPreset('broadcast');selected=0;check('player',0);presets.forEach(p=>{p.pose='ready';p.pos='center'});check('pose','ready');check('pos','center');};
window.addEventListener('keydown',e=>{if(['INPUT','SELECT','BUTTON'].includes(e.target.tagName))return;if(e.code==='Space'){e.preventDefault();play(!playing)}if(e.key==='ArrowRight')step(1);if(e.key==='ArrowLeft')step(-1)});
fill();load(4,2,.31);check('view',mode);play(false);render(performance.now());requestAnimationFrame(tick);
window.lab={W,cam,renderer,camera,load,prepare,render,place,contact,inspect,get data(){return {series,game,ri,index,time,duration,playing,mode}},jump(t){seekMotion=null;time=t;index=Math.max(0,series.findLastIndex(e=>t>=e.start));dirty=true},switchGame(g){game=g;fill();load(0)}};
})();
