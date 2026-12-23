// Optional local browser test. Run verifyReplay() with the page loaded.
function verifyReplay(){
 const lab=window.lab;const a=lab.data;const oldGame=a.game,oldRally=a.ri,oldTime=a.time;
 const metrics={games:0,rallies:0,hits:0,contactErrorMetres:0,minNetClearanceMetres:99,breaks:0,outsideBroadcast:0};
 const assert=(v,s)=>{if(!v)throw new Error(s)};
 for(let g=0;g<MATCH.games.length;g++){
  lab.switchGame(g);metrics.games++;let score=[0,0];
  MATCH.games[g].rallies.forEach((r,i)=>{
   assert(r.score_before.join()===score.join(),'score before');
   score[r.winner-1]++;assert(score.join()===r.score_after.join(),'score after');
   lab.load(i);metrics.rallies++;let series=lab.data.series;
   series.forEach((e,j)=>{
    const {h,a,b,path,s,start}=e;
    assert(s.type===r.strokes[j].type&&h===r.strokes[j].hitter,'mismatch');
    assert(e.a.z*e.b.z<0,'half court');
    if(j&&series[j-1].b.distanceTo(a)>1e-8)metrics.breaks++;
    lab.place(lab.W.players[h-1],h,start);
    let err=a.distanceTo(lab.W.players[h-1].getRacketCenter());metrics.contactErrorMetres=Math.max(metrics.contactErrorMetres,err);
    let lo=0,hi=1;for(let k=0;k<32;k++){let q=(lo+hi)/2;if(path(q).z*a.z>0)lo=q;else hi=q}
    let v=path(hi);metrics.minNetClearanceMetres=Math.min(metrics.minNetClearanceMetres,v.y-1.524-.026*(v.x/3.05)**2);
    assert(Math.abs(e.freq.reduce((a,b)=>a+b,0)-1)<1e-8,'heat normalization');
    if(lab.data.mode==='broadcast'){
     lab.jump(start+.0001);lab.camera(performance.now());
     for(let k=0;k<=40;k++){let pt=path(k/40).project(lab.cam);if(Math.abs(pt.x)>1||Math.abs(pt.y)>1){metrics.outsideBroadcast++;break}}
    }
    metrics.hits++;
   });
  });
  assert(score.join()===MATCH.games[g].score_final.join(),'final score');
 }
 lab.switchGame(oldGame);lab.load(oldRally);lab.jump(oldTime);
 assert(metrics.contactErrorMetres<1e-6&&!metrics.breaks&&metrics.minNetClearanceMetres>0,'path continuity');
 return metrics;
}
