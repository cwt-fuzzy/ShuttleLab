"""Reuse the versioned V2.0 renderer; emit a cloud-only page and cacheable assets."""
from pathlib import Path
from collections import Counter
import json, hashlib, shutil
ROOT=Path(__file__).resolve().parent
OUT=ROOT/'online_build'

def replace(text, old, new):
    if old not in text:
        raise RuntimeError('V2.0 source changed; reconcile Online adapter: '+old[:90])
    return text.replace(old,new,1)

def build():
    OUT.mkdir(exist_ok=True)
    kernel=ROOT/'results_v2_stage2'/'simulation_kernel.json'
    raw=kernel.read_bytes()
    digest=hashlib.sha256(raw).hexdigest()
    T=json.loads(raw)
    games=[json.loads((ROOT/'results_v2_decision'/f'game_trace_{name}.json').read_text(encoding='utf8')) for name in ('balanced','attack','control')]
    assert all(g['kernel_sha256']==digest for g in games)
    zones={k:[Counter(x['zone'] for x in pool)[i] for i in range(1,10)] for k,pool in T['pools'].items()}
    data=json.dumps(dict(games=games,zones=zones,kernel_sha256=digest),ensure_ascii=False,separators=(',',':')).replace('<','\\u003c')
    (OUT/'data.js').write_text('window.MATCH='+data+';\n',encoding='utf8')
    for name,src in [('three.min.js','arena_src'),('arena.js','arena_src'),('adjudication.js','live_src'),('THREE_LICENSE.txt','arena_src')]:
        shutil.copyfile(ROOT/src/name,OUT/name)
    s=(ROOT/'live_src/template.html').read_text(encoding='utf8')
    s=replace(s,'<title>ShuttleLab · 智能战术实时仿真</title>','<title>ShuttleLab Online · 实时智能对抗</title>')
    s=replace(s,'</style>','</style><link rel="stylesheet" href="/online-assets/mobile.css">')
    s=replace(s,'<b>智能战术实时仿真</b>','<b>ONLINE / 实时智能对抗</b>')
    s=replace(s,'<a class="toplink" id="backAdvisor" href="/advisor">战术决策中心 ↗</a>','<a class="toplink" id="backAdvisor" href="/research">科研证据 ↗</a>')
    s=replace(s,'<a class="toplink" href="/lab">对照实验 ↗</a>','<a class="toplink" href="/lab">轻量实验 ↗</a>')
    s=replace(s,'V2.0 · Smooth','V2.1 · Online candidate')
    s=replace(s,'连接本地引擎','连接云端引擎')
    s=replace(s,'<option value="512" selected>512 / 状态</option><option value="2048">2048 / 状态</option>','<option value="512">512 / 状态</option>')
    s=replace(s,'<main>','<main><div class="online-note">云端体验版 · 真实逐拍计算 · 比赛仅在当前浏览器暂存，服务重启或 30 分钟无操作后清除。请及时导出 JSON / 报告。</div>')
    s=replace(s,'拖动旋转 · 滚轮缩放','拖动旋转 · 滚轮 / 双指缩放')
    s=s[:s.index('<script>window.onerror=')]+'''<script src="/online-assets/data.js"></script>
<script src="/online-assets/three.min.js"></script>
<script src="/online-assets/arena.js"></script>
<script src="/online-assets/adjudication.js"></script>
<script src="/online-assets/replay.js"></script></body></html>'''
    (OUT/'live.html').write_text(s,encoding='utf8')
    j=(ROOT/'live_src/replay.js').read_text(encoding='utf8')
    j=replace(j,"const renderer=new T.WebGLRenderer({canvas,antialias:true,powerPreference:'high-performance'});",
              """const handheld=matchMedia('(max-width: 850px), (pointer: coarse)').matches;
const renderer=new T.WebGLRenderer({canvas,antialias:!handheld,powerPreference:handheld?'low-power':'high-performance'});""")
    j=replace(j,"let quality='balanced'","let quality=handheld?'smooth':'balanced'")
    j=replace(j,"shadow:true};","shadow:!handheld};")
    j=replace(j,"arena:true,net:true","arena:!handheld,net:true")
    a=j.index('canvas.onpointerdown=')
    b=j.index('canvas.onwheel=',a)
    j=j[:a]+'''const pointers=new Map();
let pinch=0;
const dist=()=>{const p=[...pointers.values()];return p.length===2?Math.hypot(p[0][0]-p[1][0],p[0][1]-p[1][1]):0};
canvas.onpointerdown=e=>{free();pointers.set(e.pointerId,[e.clientX,e.clientY]);canvas.setPointerCapture(e.pointerId);drag=[e.clientX,e.clientY,e.button===2||e.shiftKey];pinch=dist()};
canvas.onpointermove=e=>{
 if(!pointers.has(e.pointerId))return;
 pointers.set(e.pointerId,[e.clientX,e.clientY]);
 if(pointers.size===2){let d=dist();if(pinch&&d)radius=clamp(radius*pinch/d,2.5,33);pinch=d;dirty=true;return}
 if(pointers.size!==1||!drag)return;
 let x=e.clientX-drag[0],y=e.clientY-drag[1];drag[0]=e.clientX;drag[1]=e.clientY;
 if(drag[2]){aim.addScaledVector(V(1,0,0).applyQuaternion(cam.quaternion),-x*radius*.001);aim.addScaledVector(V(0,1,0).applyQuaternion(cam.quaternion),y*radius*.001);aim.y=clamp(aim.y,0,3);aim.x=clamp(aim.x,-4,4);aim.z=clamp(aim.z,-7,7)}
 else{angle-=x*.006;phi=clamp(phi-y*.006,.001,1.48)}dirty=true;
};
canvas.onpointerup=canvas.onpointercancel=canvas.onlostpointercapture=e=>{pointers.delete(e.pointerId);pinch=0;const p=[...pointers.values()][0];drag=p?[p[0],p[1],false]:null};
canvas.oncontextmenu=e=>e.preventDefault();canvas.ondblclick=()=>cameraPreset('broadcast');
'''+j[b:]
    j=j.replace('模型上限或搜索未解决 · 本局无效',"模型或云端资源上限 · 本局无效").replace('本地引擎已连接','云端引擎已连接').replace('重启本地服务器','重新加载页面').replace('部署会话不存在或连接中断 · 返回决策中心重新部署','会话已失效 · 请新建对局').replace('启动失败 · 请运行 lab_server.py','启动失败 · 请稍后重试或切换历史回放').replace("else{$('backAdvisor').href='/advisor';}","else{$('backAdvisor').href='/research';}")
    j=replace(j,"data?.action==='finish'?180000:15000","data?.action==='finish'?20000:15000")
    j=replace(j,"setLink('连接中断 · 检查后端后重开','warn')","setLink(err.code===404?'会话已过期 · 新建对局':err.code===429||err.code===503?'云端繁忙 · 稍后继续':'连接中断 · 请新建对局','warn')")
    j=replace(j,"setLink(join?'会话已失效 · 请新建对局':'启动失败 · 请稍后重试或切换历史回放','warn');","setLink(err.message||'会话已失效 · 请新建对局','warn');")
    j=replace(j,"let s=await jsonRequest('/api/match/'+liveState.session,{action:'finish',revision:liveState.revision,config:apiConfig()});",'''let s=liveState;
  // Each bounded request commits at most 24 transitions. Never retry a stale mutation.
  while(!s.game_over){
   s=await jsonRequest('/api/match/'+s.session,{action:'finish',revision:s.revision,config:apiConfig()});
   liveState=s;showServer(s);setLink('正在计算 · '+s.score.join(' : '),'busy');
   await new Promise(resolve=>setTimeout(resolve,150));
  }''')
    j=replace(j,"}catch(err){setLink('请刷新会话或在首页检查归档','warn')}","}catch(err){try{let s=await jsonRequest('/api/match/'+liveState.session);installState(s,true);showServer(s)}catch{}setLink(err.message+' · 可继续或导出记录','warn')}")
    j=replace(j,"if(s.archive&&!s.invalid_reason)location.href='/review/'+s.session;","if(s.archive&&!s.invalid_reason)location.href='/review/'+s.session;")
    # Fullscreen is not available on all mobile Safari versions.
    j=replace(j,"$('quality').value=quality;configureQuality(quality);","$('quality').value=quality;configureQuality(quality);if(!document.fullscreenEnabled)$('fs').hidden=true;")
    (OUT/'replay.js').write_text(j,encoding='utf8')
    shutil.copyfile(ROOT/'online_src/mobile.css',OUT/'mobile.css')
    print('Online renderer built:',digest[:12])

if __name__=='__main__':build()
