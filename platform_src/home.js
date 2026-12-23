document.querySelector('nav a').className='on';
document.querySelector('#file').onchange=async function(){
 const f=this.files[0],msg=document.querySelector('#msg');if(!f)return;
 msg.hidden=false;msg.textContent='正在核验逐拍记录…';
 try{const r=await fetch('/api/review/import',{method:'POST',headers:{'Content-Type':'application/json'},body:f});
 const d=await r.json();if(!r.ok)throw Error(d.error);location.href='/review/'+d.id}
 catch(e){msg.textContent=e.message}finally{this.value=''}
};
try{
 const canvas=document.querySelector('#arena'),T=THREE,A=ShuttleArena,w=A.makeWorld(),renderer=new T.WebGLRenderer({canvas,antialias:true});
 renderer.outputEncoding=T.sRGBEncoding;renderer.shadowMap.enabled=true;renderer.shadowMap.type=T.PCFSoftShadowMap;
 w.players[0].setPose(A.POSES.ready);w.players[1].setPose(A.POSES.overhead);
 const path=new T.QuadraticBezierCurve3(A.V(.5,2.1,-3.4),A.V(-.3,5.7,-1),A.V(-1.95,.06,5.1));
 const tube=new T.TubeGeometry(path,65,.017,8,false);
 w.scene.add(new T.Mesh(tube,new T.MeshBasicMaterial({color:0x92fff6})));
 w.shuttle.position.copy(path.getPoint(.56));w.shuttle.scale.setScalar(3);
 const cam=new T.PerspectiveCamera(27,1,.1,90);cam.position.set(12,10,14);cam.lookAt(0,.66,0);
 new ResizeObserver(()=>{const x=canvas.clientWidth,y=canvas.clientHeight;renderer.setSize(x*1.4,y*1.4,false);cam.aspect=x/y;cam.fov=Math.max(26,54/cam.aspect);cam.updateProjectionMatrix();renderer.render(w.scene,cam)}).observe(canvas);
}catch(e){document.querySelector('#arena').hidden=true}
