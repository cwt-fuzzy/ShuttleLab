/* Repeatable frontend regression against the Python event ledger. */
const assert=require('node:assert/strict'),fs=require('node:fs'),R=require('./live_src/adjudication.js');
const f=JSON.parse(fs.readFileSync('results_v2_final/score_fixtures.json')),counts={};
for(const r of f){
 const p=R.pointOf(r),k='H'+p.last_hitter+'_W'+p.winner;
 counts[k]=(counts[k]||0)+1;
 for(const v of [false,true,false,true]){
  const hud=R.scoreboard(r,v);
  assert.deepEqual(hud.score,v?r.score_after:r.score_before);
  assert.equal(hud.point?.winner,v?r.winner:undefined);
 }
 for(const type of ['SERVE','CLEAR','LIFT','ATTACK','NET','DROP','DRIVE']){
  const pos=R.landing(p,{x:1.72,z:4.5},p.last_hitter,type);
  assert.equal(Math.abs(pos.x)>2.59||Math.abs(pos.z)>6.7,p.winner!==p.last_hitter);
  assert.equal(Math.sign(pos.z),p.last_hitter===1?-1:1);
 }
}
const bad=structuredClone(f[0]);bad.score_after[0]++;assert.throws(()=>R.pointOf(bad));
assert(!R.terminal([21,20]));assert(R.terminal([30,29]));assert(R.terminal([29,30]));
const checks={status:'PASS',fixtures:f.length,combinations:counts,landing_checks:f.length*7,hud_checks:f.length*4};
fs.writeFileSync('results_v2_final/ui_checks.json',JSON.stringify(checks,null,2));console.log(checks)
