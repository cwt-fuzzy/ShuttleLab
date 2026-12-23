// ShuttleLab Stage 3C | Original procedural 3D arena. Three.js r128, MIT.
(function(global){
'use strict';
const T=global.THREE;
const C={length:13.4,width:5.18,doubles:6.10,shortService:1.98,longDoubles:.76,line:.04,netCenter:1.524,netPost:1.55,netDepth:.76};
const V=(x=0,y=0,z=0)=>new T.Vector3(x,y,z);
const clamp=(x,a,b)=>Math.max(a,Math.min(b,x));
const deg=x=>x*Math.PI/180;
const sr=c=>new T.Color(c).convertSRGBToLinear();
const mat=(color,extra={})=>new T.MeshStandardMaterial({color:sr(color),roughness:.76,metalness:.025,...extra});
const basic=(color,extra={})=>new T.MeshBasicMaterial({color:sr(color),...extra});
const geo={box:new T.BoxGeometry(1,1,1),sphere:new T.SphereGeometry(1,20,14),smooth:new T.SphereGeometry(1,28,20),cyl:new T.CylinderGeometry(1,1,1,16),disk:new T.CircleGeometry(1,48)};
function mesh(g,m,parent,shadow=true){
 const o=new T.Mesh(g,m);if(parent)parent.add(o);o.castShadow=shadow;o.receiveShadow=true;return o;
}
function box(p,m,x,y,z,w,h,d,shadow=true){const o=mesh(geo.box,m,p,shadow);o.position.set(x,y,z);o.scale.set(w,h,d);return o;}
function ell(p,m,x,y,z,rx,ry,rz,shadow=true){const o=mesh(geo.sphere,m,p,shadow);o.position.set(x,y,z);o.scale.set(rx,ry,rz);return o;}
function segment(p,m,a,b,r1=.04,r2=r1,existing=null){
 const o=existing||mesh(new T.CylinderGeometry(r2,r1,1,16),m,p);
 const d=b.clone().sub(a);o.position.copy(a).add(b).multiplyScalar(.5);o.scale.y=Math.max(.0001,d.length());o.quaternion.setFromUnitVectors(V(0,1,0),d.normalize());return o;
}
function loft(parent,material,rings,segments=28){
 const verts=[],idx=[];
 for(const [y,rx,rz,z=0,x=0] of rings){for(let i=0;i<segments;i++){let a=i*2*Math.PI/segments;verts.push(x+rx*Math.cos(a),y,z+rz*Math.sin(a));}}
 for(let r=0;r<rings.length-1;r++)for(let i=0;i<segments;i++){let a=r*segments+i,b=r*segments+(i+1)%segments,c=a+segments,d=b+segments;idx.push(a,c,b,b,c,d);}
 // cap with center vertex
 const first=rings[0],last=rings[rings.length-1];let a=verts.length/3;verts.push(first[4]||0,first[0],first[3]||0,last[4]||0,last[0],last[3]||0);
 for(let i=0;i<segments;i++){idx.push(a,i,(i+1)%segments);idx.push(a+1,(rings.length-1)*segments+(i+1)%segments,(rings.length-1)*segments+i);}
 const g=new T.BufferGeometry();g.setAttribute('position',new T.Float32BufferAttribute(verts,3));g.setIndex(idx);g.computeVertexNormals();
 return mesh(g,material,parent);
}
function polyLine(parent,points,color,opacity=1){let g=new T.BufferGeometry().setFromPoints(points);let o=new T.Line(g,new T.LineBasicMaterial({color:sr(color),transparent:opacity<1,opacity}));parent.add(o);return o;}
function lineSegments(parent,points,color,opacity=1){let o=new T.LineSegments(new T.BufferGeometry().setFromPoints(points),new T.LineBasicMaterial({color:sr(color),transparent:opacity<1,opacity}));parent.add(o);return o;}
function curveTube(parent,pts,r,material,segments=40){
 return mesh(new T.TubeGeometry(new T.CatmullRomCurve3(pts,false,'centripetal'),segments,r,8,false),material,parent,false);
}
// Batch immutable repeated stadium/court geometry, reducing draw calls without
// changing the geometry, materials, camera cutaway, or any articulated player.
function batchStatic(group){
 const groups=new Map();
 for(const o of [...group.children]){
  if(!o.isMesh||o.isInstancedMesh||o.children.length||Array.isArray(o.material)||o.material.transparent)continue;
  const g=o.geometry;
  if(!['BoxGeometry','CylinderGeometry','SphereGeometry'].includes(g.type))continue;
  const key=g.type+JSON.stringify(g.parameters)+'|'+o.material.uuid+'|'+o.castShadow+'|'+o.receiveShadow;
  if(!groups.has(key))groups.set(key,[]);
  groups.get(key).push(o);
 }
 for(const list of groups.values()){
  if(list.length<3)continue;
  const first=list[0],batched=new T.InstancedMesh(first.geometry,first.material,list.length);
  batched.name='Static batch';batched.castShadow=first.castShadow;batched.receiveShadow=first.receiveShadow;batched.frustumCulled=false;
  list.forEach((o,i)=>{o.updateMatrix();batched.setMatrixAt(i,o.matrix);group.remove(o)});
  batched.instanceMatrix.needsUpdate=true;group.add(batched);
 }
}
function seeded(seed=123){return ()=>{seed=(Math.imul(1664525,seed)+1013904223)>>>0;return seed/4294967296;};}
function tex(canvas){const a=new T.CanvasTexture(canvas);a.encoding=T.sRGBEncoding;a.anisotropy=4;return a;}
function canvas2d(w,h){const can=document.createElement('canvas');can.width=w;can.height=h;return [can,can.getContext('2d')];}
function makeCourtTex(){
 const [can,ctx]=canvas2d(512,512),rnd=seeded(278);
 ctx.fillStyle='#16835f';ctx.fillRect(0,0,512,512);
 for(let i=0;i<26000;i++){const g=Math.floor(80+rnd()*70);ctx.fillStyle='rgba('+g+','+(g+30)+','+(g+23)+','+(.03+rnd()*.10)+')';ctx.fillRect(rnd()*512,rnd()*512,.5+rnd()*1.3,.5+rnd()*1.3)}
 for(let i=0;i<512;i+=64){ctx.fillStyle=i%128===0?'rgba(255,255,255,.014)':'rgba(0,0,0,.018)';ctx.fillRect(i,0,64,512)}
 const t=tex(can);t.wrapS=t.wrapT=T.RepeatWrapping;t.repeat.set(5,10);return t;
}
function makeWoodTex(){
 const [can,ctx]=canvas2d(512,512),rnd=seeded(121);
 ctx.fillStyle='#58432d';ctx.fillRect(0,0,512,512);
 for(let y=0;y<512;y+=32){for(let x=-128;x<512;x+=128){let xx=x+(y/32%2)*64;const a=72+Math.floor(rnd()*7);
  ctx.fillStyle='rgb('+Math.floor(a*1.48)+','+Math.floor(a*1.09)+','+Math.floor(a*.74)+')';ctx.fillRect(xx,y,127,31);
  for(let k=0;k<13;k++){ctx.fillStyle='rgba(20,14,7,'+(.02+rnd()*.085)+')';ctx.fillRect(xx+rnd()*100,y+rnd()*31,15+rnd()*50,.5)}
 }}
 let t=tex(can);t.wrapS=t.wrapT=T.RepeatWrapping;t.repeat.set(10,12);return t;
}
function textSprite(text,opts={}){
 const [can,ctx]=canvas2d(512,128);ctx.clearRect(0,0,512,128);ctx.textAlign='center';ctx.textBaseline='middle';
 if(opts.bg){ctx.fillStyle=opts.bg;ctx.beginPath();ctx.roundRect?ctx.roundRect(8,16,496,96,20):ctx.rect(8,16,496,96);ctx.fill();}
 ctx.font=(opts.weight||'700')+' '+(opts.font||46)+'px Arial,sans-serif';ctx.fillStyle=opts.color||'#ffffff';ctx.fillText(text,256,64);
 let sp=new T.Sprite(new T.SpriteMaterial({map:tex(can),transparent:true,depthTest:opts.depthTest!==false,depthWrite:false}));sp.scale.set(opts.width||1.6,(opts.width||1.6)/4,1);return sp;
}
function bannerTexture(lines,accent='#54d4b6'){
 const [can,ctx]=canvas2d(1024,256);
 ctx.fillStyle='#101f2d';ctx.fillRect(0,0,1024,256);
 ctx.fillStyle=accent;ctx.fillRect(0,0,16,256);ctx.fillRect(16,238,1008,4);
 ctx.fillStyle='#e8f4f8';ctx.font='700 78px Arial';ctx.fillText(lines[0],55,108);
 ctx.fillStyle='#9fb5c6';ctx.font='400 30px Arial';ctx.fillText(lines[1],58,167);
 ctx.fillStyle=accent;ctx.font='700 24px Arial';ctx.fillText('SPORTS SCIENCE  /  SIMULATION LAB',58,210);return tex(can);
}
function board(parent,texture,w,h,position,rotation=0){
 const o=mesh(new T.PlaneGeometry(w,h),new T.MeshBasicMaterial({map:texture,side:T.DoubleSide}),parent,false);o.position.copy(position);o.rotation.y=rotation;return o;
}
// A full-scale court: x = width, z = length, y = up.
function makeCourt(scene){
 const court=new T.Group();court.name='Court';scene.add(court);
 const cloth=makeCourtTex(),rough=cloth.clone();rough.encoding=T.LinearEncoding;rough.needsUpdate=true;
 const courtM=mat(0xffffff,{map:cloth,roughnessMap:rough,roughness:1,metalness:0});
 const edgeM=mat(0x163738),lineM=mat(0xeaf4e8,{roughness:.57});
 box(court,edgeM,0,-.055,0,8.5,.105,16.1,false);
 box(court,mat(0x095344),0,-.017,0,8.4,.023,16,false);box(court,courtM,0,-.004,0,C.doubles,.010,C.length,false);
 const marks=new T.Group();marks.name='Court markings';court.add(marks);
 const L=C.length, W=C.width, D=C.doubles, t=C.line;
 const mark=(x,z,w,d)=>box(marks,lineM,x,.008,z,w,.008,d,false);
 // boundary measurements are outer-edge dimensions.
 for(const s of [-1,1]){
  mark(s*(D/2-t/2),0,t,L);
  mark(s*(W/2-t/2),0,t,L);
  mark(0,s*(L/2-t/2),D,t);
  mark(0,s*(C.shortService+t/2),D,t);
  mark(0,s*(L/2-C.longDoubles-t/2),D,t);
  mark(0,s*(C.shortService+(L/2-C.shortService)/2),t,L/2-C.shortService);
 }
 // Designated OUT apron in slightly darker panels, no false boundary.
 const apronM=mat(0x0d473f);for(const s of [-1,1]){box(court,apronM,s*3.76,.001,0,0.72,.003,15.55,false);box(court,apronM,0,.001,s*7.55,8.2,.003,.66,false);}
 const grid=new T.Group();grid.name='Schematic tactical grid';court.add(grid);
 grid.visible=false;
 const net=new T.Group();net.name='Net assembly';court.add(net);
 const postM=mat(0x223d53,{metalness:.5,roughness:.36}),postCap=mat(0x75a1b3,{metalness:.65,roughness:.35}),floorM=mat(0x101c26);
 for(const s of [-1,1]){
  const x=s*C.doubles/2;
  box(net,floorM,x,.047,0,.38,.095,.64);
  segment(net,postM,V(x,.08,0),V(x,C.netPost,0),.033,.031);
  ell(net,postCap,x,C.netPost,0,.045,.045,.045);
 }
 const top=x=>C.netCenter+(C.netPost-C.netCenter)*(x/(D/2))**2;
 const [ct,cc]=canvas2d(512,128);cc.fillStyle='rgba(9,18,28,.13)';cc.fillRect(0,0,512,128);
 cc.fillStyle='rgba(6,15,24,.85)';for(let i=0;i<512;i+=8)cc.fillRect(i,0,1.45,128);for(let i=0;i<128;i+=8)cc.fillRect(0,i,512,1.45);
 let tm=tex(ct);tm.wrapS=tm.wrapT=T.RepeatWrapping;tm.repeat.set(4,2);
 const netplane=mesh(new T.PlaneGeometry(D,.725),new T.MeshBasicMaterial({map:tm,transparent:true,depthWrite:false,side:T.DoubleSide}),net,false);netplane.position.y=1.13;
  const tape=mat(0xe8efe8,{roughness:.85,side:T.DoubleSide});
 const v=[],inds=[];for(let i=0;i<=64;i++){let x=-D/2+i*D/64;v.push(x,top(x),0,x,top(x)-.055,0);if(i<64){let j=i*2;inds.push(j,j+1,j+2,j+1,j+3,j+2)}}
 let g=new T.BufferGeometry();g.setAttribute('position',new T.Float32BufferAttribute(v,3));g.setIndex(inds);g.computeVertexNormals();mesh(g,tape,net,false);
 const bottomPts=[];for(let i=0;i<=30;i++){let x=-D/2+i*D/30;bottomPts.push(V(x,top(x)-C.netDepth,0));}
 polyLine(net,bottomPts,0xa3b9b9,.8);
 batchStatic(marks);batchStatic(net);batchStatic(court);
 return {court,net,grid,marks};
}
// Stadium models are separate from the court. Near-side seating is cut away as the camera moves.
function makeRibbon(repeat=5){
 const [a,c]=canvas2d(2048,256);c.fillStyle='#071827';c.fillRect(0,0,2048,256);c.fillStyle='#299793';c.fillRect(0,0,2048,7);c.fillStyle='#a4beca';c.font='italic 900 135px Arial';c.fillText('SHUTTLELAB',80,177);c.fillStyle='#4ba799';c.font='bold 100px Arial';c.fillText('COURT  01',1230,167);for(let i=0;i<3;i++){c.fillStyle=['#288f98','#299793','#93bfcc'][i];c.fillRect(1070+i*30,62,15,123)}
 const m=tex(a);m.wrapS=T.RepeatWrapping;m.repeat.x=repeat;return m;
}
function makeArena(scene){
 const arena=new T.Group();arena.name='Stadium';scene.add(arena);
 box(arena,mat(0x948780,{map:makeWoodTex(),roughness:.66}),0,-.112,0,33,.10,34,false);
 const rail=mat(0x263746,{metalness:.35}),beam=mat(0x344654,{metalness:.4}),deck=mat(0x263039),wall=mat(0x14242e);
 const seatGeo=new T.BoxGeometry(.50,.13,.48),backGeo=new T.BoxGeometry(.50,.42,.10);
 const seats=[mat(0x183047),mat(0x25415c),mat(0x102436)];
 const sides=[];
 const rn=seeded(840);
 function makeStand(length,z,rot){
  let gr=new T.Group();arena.add(gr);gr.position.set(0,0,z);gr.rotation.y=rot;
  const rows=5,n=Math.floor(length/.66),nSeats=n*rows,counts=[[],[],[]];
  for(let r=0;r<rows;r++){
   let yy=r*.43+.15,zz=r*.76;
   box(gr,deck,0,yy-.1,zz,length,.20,.75,false);
   box(gr,wall,0,yy-.28,zz+.34,length,.38,.15,false);
   for(let i=0;i<n;i++){if(i%11===5)continue;let x=(i-(n-1)/2)*.66;let k=Math.floor(rn()*3);counts[k].push([x,yy+.12,zz]);}
  }
  for(let k=0;k<3;k++){
   const a=new T.InstancedMesh(seatGeo,seats[k],counts[k].length),b=new T.InstancedMesh(backGeo,seats[k],counts[k].length);
   let ob=new T.Object3D();counts[k].forEach(([x,y,z],i)=>{ob.position.set(x,y,z);ob.updateMatrix();a.setMatrixAt(i,ob.matrix);ob.position.set(x,y+.22,z+.24);ob.updateMatrix();b.setMatrixAt(i,ob.matrix)});
   gr.add(a,b);a.receiveShadow=b.receiveShadow=true;
  }
  box(gr,wall,0,2.35,4.05,length+.3,4.7,.30,false);
  box(gr,rail,0,.58,-.52,length,.071,.071,false);
  for(let x=-length/2;x<=length/2;x+=1.6)segment(gr,rail,V(x,.02,-.52),V(x,.59,-.52),.025,.025);
  box(gr,wall,0,.27,-.72,length,.5,.12,false);
  const banner=bannerTexture(['SHUTTLELAB','COURT 01   /   RESEARCH ARENA']);
  board(gr,banner,5.8,1.45,V(0,3.12,3.87),Math.PI);
  // Panelled back wall, LED ribbon and seated silhouettes.
  box(gr,wall,0,5.55,4.25,length,7.6,.22,false);
  for(let x=-length/2+.45;x<length/2;x+=1.15)box(gr,beam,x,5.3,4.06,.032,6.5,.038,false);
  box(gr,basic(0x3a8295),0,4.19,3.92,length,.025,.06,false);
  const people=[];for(const arr of counts)for(const a of arr)if(rn()<.72)people.push(a);
  for(const head of [true,false]){
   const ins=new T.InstancedMesh(new T.SphereGeometry(1,8,6),mat(0xffffff),people.length);let ob=new T.Object3D();
   people.forEach(([x,y,z],i)=>{ob.position.set(x,y+(head?.55:.27)+.045*rn(),z-.02);ob.scale.set(head?.099:.20,head?.125:.245,head?.098:.12);ob.updateMatrix();ins.setMatrixAt(i,ob.matrix);ins.setColorAt(i,sr((head?[0x786861,0x715853,0x4e3931]:[0x2e4957,0x49566b,0x384256,0x234d64,0x78463c,0x2a343c])[Math.floor(rn()*(head?3:6))]).multiplyScalar(.76));});gr.add(ins);
  }
  const ad=makeRibbon();board(gr,ad,length,.55,V(0,.33,-.802),Math.PI);
  for(let k=-1;k<=1;k++){box(gr,basic(0xb9d7e2),k*length*.33,4.6,3.84,1.8,.06,.08,false);}
  batchStatic(gr);return gr;
 }
 // Local stand faces the court along -z, rows grow along +z.
 const far=makeStand(17,10.0,Math.PI);far.position.z=-10.0;sides.push({group:far,axis:'z',sign:-1});
 const near=makeStand(17,10.0,0);sides.push({group:near,axis:'z',sign:1});
 const right=makeStand(17,0,Math.PI/2);right.position.x=6.18;sides.push({group:right,axis:'x',sign:1});
 const left=makeStand(17,0,-Math.PI/2);left.position.x=-6.18;sides.push({group:left,axis:'x',sign:-1});
 // Perimeter advertisement panels on floor (readable original wordmark, no external brands).
 const adtex=makeRibbon(2);
 for(const s of [-1,1]){
   box(arena,wall,s*4.7,.20,0,.16,.4,5.3,false);
   board(arena,adtex,5.1,.35,V(s*4.60,.21,0),-s*Math.PI/2);
 }
 // Roof lamps visible only at low camera angles. Physical illumination uses key and fill lights.
 const shell=mesh(new T.CylinderGeometry(24,24,18,48,1,true),basic(0x0a1420,{side:T.BackSide}),arena,false);shell.position.y=6;
 const roof=new T.Group();arena.add(roof);
 const lum=mat(0xb3e9f8,{emissive:0xa8d8ef,emissiveIntensity:1.35,roughness:.4});
 for(const z of [-7,0,7]){
  box(roof,beam,0,9.2,z,16,.15,.16,false);
  box(roof,beam,0,10.05,z,16,.12,.12,false);
  for(let x=-7;x<7;x+=1.8){segment(roof,beam,V(x,9.24,z),V(x+1.8,10,z),.04,.04);}
  for(const x of [-5.8,-2.9,0,2.9,5.8]){box(roof,rail,x,9.09,z,1.00,.23,.39,false);box(roof,lum,x,8.963,z,0.90,.035,.31,false);}
 }
 batchStatic(roof);batchStatic(arena);
 return {arena,sides,roof};
}
// Joint-based athlete. All joint coordinates are in a local right-handed y-up frame, +z forward.
const POSES={
 ready:{hip:[0,.90,-.03],chest:[0,1.36,.025],neck:[0,1.51,.025],
  shL:[-.218,1.36,.02],shR:[.218,1.36,.02],elL:[-.32,1.09,.15],elR:[.37,1.16,.17],handL:[-.25,1.12,.37],handR:[.30,1.26,.42],
  hipL:[-.115,.86,-.03],hipR:[.115,.86,-.03],kneeL:[-.24,.46,.12],kneeR:[.25,.45,.03],ankL:[-.31,.105,.02],ankR:[.28,.105,-.1],
  racket:[.18,.68,.34]},
 serve:{hip:[0,.93,-.03],chest:[0,1.39,.015],neck:[0,1.54,.015],
  shL:[-.215,1.38,.015],shR:[.215,1.38,.015],elL:[-.30,1.14,.22],elR:[.35,1.12,.15],handL:[-.08,1.14,.41],handR:[.20,1.07,.42],
  hipL:[-.11,.90,-.03],hipR:[.11,.90,-.03],kneeL:[-.19,.49,.12],kneeR:[.19,.5,-.13],ankL:[-.21,.105,.20],ankR:[.22,.105,-.26],
  racket:[-.16,-.16,.68]},
 overhead:{hip:[0,.96,-.02],chest:[.025,1.43,.00],neck:[.02,1.58,0],
  shL:[-.20,1.42,0],shR:[.245,1.42,0],elL:[-.35,1.29,.20],elR:[.36,1.66,.04],handL:[-.22,1.4,.43],handR:[.34,1.93,.19],
  hipL:[-.105,.93,-.02],hipR:[.11,.93,-.02],kneeL:[-.26,.50,.12],kneeR:[.25,.54,-.11],ankL:[-.28,.105,.17],ankR:[.29,.105,-.17],
  racket:[.09,.69,.35]},
 lunge:{hip:[.04,.72,.04],chest:[.025,1.18,.12],neck:[.025,1.32,.145],
  shL:[-.20,1.18,.12],shR:[.24,1.18,.12],elL:[-.36,.96,-.02],elR:[.40,.96,.36],handL:[-.45,.99,-.12],handR:[.31,.93,.63],
  hipL:[-.09,.69,.04],hipR:[.17,.69,.04],kneeL:[-.23,.34,-.24],kneeR:[.21,.41,.48],ankL:[-.33,.105,-.59],ankR:[.32,.105,.68],
  racket:[.06,.22,.75]}
};
function makeRacket(parent,accent){
 const g=new T.Group();parent.add(g);g.name='Badminton racket';
 const black=mat(0x222b33,{roughness:.65}),shaft=mat(0xa5b4bf,{metalness:.75,roughness:.27}),head=mat(accent,{metalness:.45,roughness:.35});
 segment(g,black,V(0,-.10,0),V(0,.10,0),.019,.019);
 for(let i=0;i<7;i++)segment(g,mat(0x35404b),V(0,-.095+i*.025,0),V(0,-.081+i*.025,0),.0195,.0195);
 segment(g,shaft,V(0,.1,0),V(0,.36,0),.007,.006);
 const ring=[];for(let i=0;i<=64;i++){let a=2*Math.PI*i/64;ring.push(V(.106*Math.cos(a),.48+.132*Math.sin(a),0));}
 curveTube(g,ring,.009,head,64);
 const strings=[];for(let x=-.088;x<=.089;x+=.018){let h=.124*Math.sqrt(Math.max(0,1-(x/.101)**2));strings.push(V(x,.48-h,0),V(x,.48+h,0));}
 for(let y=-.108;y<=.109;y+=.018){let w=.099*Math.sqrt(Math.max(0,1-(y/.126)**2));strings.push(V(-w,.48+y,0),V(w,.48+y,0));}
 lineSegments(g,strings,0xe2ecea,.94);return g;
}
class Player{
 constructor(scene,color,name,id){
  this.root=new T.Group();this.root.name=name;scene.add(this.root);this.name=name;this.id=id;this.color=color;
  this.body=new T.Group();this.root.add(this.body);
  const skin=mat(id===1?0xc28b65:0xb77f5b),skin2=mat(id===1?0xad7254:0xa26b4b),jersey=mat(color,{emissive:sr(color),emissiveIntensity:.16}),darkJ=mat(id===1?0x103b51:0x623022),white=mat(0xe6eceb),shorts=mat(0x192a38),hair=mat(0x29231e),shoe=mat(0xe6e7df),sole=mat(0x394650),iris=mat(0x251c17),sock=mat(0xd7e7e9);
  this.parts={};const p=this.parts;
  // Torso tapers from waist toward the shoulders; head, shorts and limbs are separately articulated.
  p.torso=new T.Group();this.body.add(p.torso);
  loft(p.torso,jersey,[[0,.139,.100],[.10,.167,.110],[.28,.193,.121],[.43,.217,.112],[.51,.145,.090],[.57,.069,.064]]);
  loft(p.torso,darkJ,[[0,.143,.103],[.032,.145,.106]]);
  // Front shoulder panels and chest stripe, no trademark.
  box(p.torso,darkJ,0,.356,.111,.32,.07,.019);
  box(p.torso,white,0,.353,.125,.078,.025,.009);
  const patchTexture=(()=>{let [a,c]=canvas2d(256,256);c.fillStyle='rgba(0,0,0,0)';c.clearRect(0,0,256,256);c.fillStyle='#f3fafb';c.font='bold 170px Arial';c.textAlign='center';c.textBaseline='middle';c.fillText(String(id),128,136);return tex(a);})();
  const front=mesh(new T.PlaneGeometry(.16,.16),new T.MeshBasicMaterial({map:patchTexture,transparent:true,depthWrite:false}),p.torso,false);front.position.set(0,.245,.125);
  const back=front.clone();back.position.z=-.128;back.rotation.y=Math.PI;p.torso.add(back);
  p.pelvis=new T.Group();this.body.add(p.pelvis);loft(p.pelvis,shorts,[[-.10,.18,.113],[.015,.165,.116],[.09,.146,.098]]);
  p.head=new T.Group();this.body.add(p.head);
  ell(p.head,skin,0,.122,0,.097,.132,.093);
  ell(p.head,skin,0,.064,.019,.081,.078,.080);
  ell(p.head,skin2,0,-.01,0,.052,.064,.052);
  ell(p.head,hair,0,.19,-.004,.100,.079,.095);
  ell(p.head,hair,0,.145,-.055,.096,.086,.047);
  for(const s of [-1,1]){
    ell(p.head,skin,s*.092,.111,0,.019,.032,.021);
    ell(p.head,white,s*.037,.136,.084,.016,.007,.006);
    ell(p.head,iris,s*.037,.136,.090,.007,.007,.004);
    const b=ell(p.head,hair,s*.037,.157,.087,.026,.005,.004);b.rotation.z=s*.06;
  }
  ell(p.head,skin2,0,.113,.098,.017,.027,.023);
  ell(p.head,skin2,0,.080,.095,.025,.004,.005);
  for(const s of ['L','R']){
   p[s]={};
   let o=p[s];
   o.shoulder=ell(this.body,jersey,0,0,0,.092,.086,.085);
   o.sleeve=segment(this.body,jersey,V(),V(0,.1,0),.085,.075);
   o.upper=segment(this.body,skin,V(),V(0,.1,0),.059,.047);
   o.elbow=ell(this.body,skin,0,0,0,.048,.050,.048);
   o.forearm=segment(this.body,skin,V(),V(0,.1,0),.048,.031);
   o.hand=ell(this.body,skin,0,0,0,.043,.060,.042);
   o.thigh=segment(this.body,shorts,V(),V(0,.1,0),.099,.087);
   o.legUpper=segment(this.body,skin,V(),V(0,.1,0),.084,.055);
   o.knee=ell(this.body,skin,0,0,0,.061,.064,.061);
   o.shin=segment(this.body,skin,V(),V(0,.1,0),.061,.039);
   o.sock=segment(this.body,sock,V(),V(0,.1,0),.043,.046);
   o.foot=new T.Group();this.body.add(o.foot);
   ell(o.foot,sole,0,.035,.045,.075,.035,.151);
   ell(o.foot,shoe,0,.073,.055,.070,.050,.14);
   ell(o.foot,darkJ,0,.083,-.035,.071,.047,.045);
   for(let i=0;i<4;i++)box(o.foot,darkJ,0,.117,.025+i*.021,.067,.006,.009,false);
  }
  const trim=mat(0xe6f6ed);for(const s of ['L','R']){p[s].cuff=segment(this.body,trim,V(),V(0,.1,0),.077,.076);p[s].wrist=segment(this.body,darkJ,V(),V(0,.1,0),.039,.039);}
  this.racket=makeRacket(this.body,color);
  // Soft circular selection ring is off by default, but remains a true floor mesh.
  this.ring=mesh(new T.RingGeometry(.407,.45,64),basic(color,{transparent:true,opacity:.95,side:T.DoubleSide}),this.root,false);this.ring.rotation.x=-Math.PI/2;this.ring.position.y=.025;this.ring.visible=false;
  this.label=textSprite(name,{color:'#ffffff',bg:id===1?'#164d69eb':'#8c4b2deb',width:.68,font:62,depthTest:false});this.label.position.y=2.13;this.root.add(this.label);
  this.pose='ready';this.setPose('ready');
 }
 setPosition(x,z,angle){this.root.position.set(x,0,z);this.root.rotation.y=angle;this.root.updateMatrixWorld(true);}
 setPose(pose){
  let d=typeof pose==='string'?POSES[pose]:pose;if(!d)throw Error('Unknown pose');
  if(typeof pose==='string')this.pose=pose;
  const p=this.parts,v=k=>V(...d[k]);
  p.pelvis.position.copy(v('hip'));
  p.torso.position.copy(v('hip'));p.torso.quaternion.setFromUnitVectors(V(0,1,0),v('neck').sub(v('hip')).normalize());
  // Torso has fixed anatomical dimensions; position is set at the physical hip.
  p.head.position.copy(v('neck'));
  const put=(m,x)=>m.position.copy(x),seg=(m,a,b)=>segment(null,null,a,b,0,0,m);
  for(const s of ['L','R']){
   const o=p[s],sh=v('sh'+s),el=v('el'+s),ha=v('hand'+s),hp=v('hip'+s),kn=v('knee'+s),ank=v('ank'+s);
   let sleeveEnd=sh.clone().lerp(el,.46);put(o.shoulder,sh);seg(o.sleeve,sh,sleeveEnd);seg(o.cuff,sh.clone().lerp(el,.393),sleeveEnd);seg(o.wrist,el.clone().lerp(ha,.76),el.clone().lerp(ha,.88));seg(o.upper,sleeveEnd,el);put(o.elbow,el);seg(o.forearm,el,ha);put(o.hand,ha);o.hand.quaternion.setFromUnitVectors(V(0,1,0),ha.clone().sub(el).normalize());
   let shortEnd=hp.clone().lerp(kn,.56);seg(o.thigh,hp,shortEnd);seg(o.legUpper,shortEnd,kn);put(o.knee,kn);const sockTop=ank.clone().lerp(kn,.29);seg(o.shin,kn,sockTop);seg(o.sock,sockTop,ank);
   o.foot.position.set(ank.x,0,ank.z);o.foot.rotation.y=s==='L'?-.13:.13;
  }
  this.racket.position.copy(v('handR'));this.racket.quaternion.setFromUnitVectors(V(0,1,0),V(...d.racket).normalize());this.racket.rotateY(.3);this.racket.updateMatrixWorld(true);
 }
 setSelected(value){this.ring.visible=true;this.ring.material.opacity=value?1:.78;}
 getRacketCenter(){return this.racket.localToWorld(V(0,.48,0));}
}
function makeShuttle(parent){
 const g=new T.Group();parent.add(g);g.name='Shuttlecock';
 const cork=mat(0xf5edd5),feather=mat(0xf6fcf9,{side:T.DoubleSide,roughness:.92}),band=mat(0x326d5d);
 ell(g,cork,0,-.014,0,.014,.016,.014);
 segment(g,band,V(0,-.004,0),V(0,.005,0),.015,.015);
 for(let i=0;i<16;i++){
  const a=i*Math.PI*2/16,b=a+.085;
  const r0=.012,r1=.032;
  let vv=[r0*Math.cos(a),0,r0*Math.sin(a),r1*Math.cos(a-.105),.068,r1*Math.sin(a-.105),r1*Math.cos(b+.105),.068,r1*Math.sin(b+.105)];
  let geom=new T.BufferGeometry();geom.setAttribute('position',new T.Float32BufferAttribute(vv,3));geom.computeVertexNormals();mesh(geom,feather,g,false);
  segment(g,feather,V(r0*Math.cos(a),.004,r0*Math.sin(a)),V(r1*Math.cos(a),.067,r1*Math.sin(a)),.00065,.00045);
 }
 // Small and physically sized by default. Optional visibility enlargement only for scene inspection.
 g.position.set(.2,1.42,2.6);g.rotation.z=-.42;return g;
}
function makeWorld(){
 const scene=new T.Scene();scene.background=sr(0x091324);scene.fog=new T.Fog(sr(0x091324),22,46);
 const hemi=new T.HemisphereLight(sr(0xe1edff),sr(0x8aa6b3),.38);scene.add(hemi);
 const key=new T.DirectionalLight(sr(0xf4fff9),.48);key.position.set(-3.5,12.0,5.0);key.castShadow=true;
 key.shadow.mapSize.set(2048,2048);key.shadow.camera.left=-10;key.shadow.camera.right=10;key.shadow.camera.top=10;key.shadow.camera.bottom=-10;key.shadow.camera.near=.5;key.shadow.camera.far=28;key.shadow.normalBias=.018;key.shadow.bias=-.00023;key.shadow.radius=3;scene.add(key);scene.add(key.target);
 const fill=new T.DirectionalLight(sr(0xc5e5ff),.23);fill.position.set(8,5,-7);scene.add(fill);
 for(let x of [-2.4,2.4])for(let z of [-4,4]){
  let l=new T.SpotLight(sr(0xf3fff9),.95,18,.535,.67,1);l.position.set(x,8.7,z);l.target.position.set(x*.43,0,z*.86);scene.add(l,l.target)
 }
 const ground=makeCourt(scene),stadium=makeArena(scene);
 const players=[new Player(scene,0x00c6da,'P1',1),new Player(scene,0xff681d,'P2',2)];
 players[0].setPosition(-.45,3.5,Math.PI);players[1].setPosition(.45,-3.5,0);
 const shuttle=makeShuttle(scene);return {scene,ground,stadium,players,shuttle,key};
}
global.ShuttleArena={C,POSES,Player,makeWorld,mat,basic,sr,tex,canvas2d,V,mesh,deg,clamp,seeded};
})(window);
