"""Eight-stroke real WebGL continuity regression; DELAY_MS default 180."""
import sys,os,time,json,threading,tempfile,logging
from pathlib import Path
os.chdir(Path(__file__).resolve().parent)
from lab_server import create_app
from werkzeug.serving import make_server
from playwright.sync_api import sync_playwright
logging.getLogger('werkzeug').setLevel(logging.ERROR)
with tempfile.TemporaryDirectory() as t:
 pth=Path(t);app=create_app(archive_dir=pth/'archive',job_dir=pth/'jobs',sens_dir=pth/'sens')
 srv=make_server('127.0.0.1',0,app,threaded=True)
 threading.Thread(target=srv.serve_forever,daemon=True).start()
 with sync_playwright() as p:
  browser=p.chromium.launch(executable_path=os.getenv('CHROMIUM_PATH'),args=['--no-sandbox','--use-gl=angle','--use-angle=swiftshader','--enable-unsafe-swiftshader','--disable-dev-shm-usage'])
  page=browser.new_page(viewport={'width':1280,'height':800});errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
  delay=float(os.environ.get('DELAY_MS','180'))
  def route(r):
   data=r.request.post_data_json if r.request.method=='POST' else {}
   if data and data.get('action')=='step':time.sleep(delay/1000)
   r.continue_()
  page.route('**/api/match/**',route)
  page.goto('http://127.0.0.1:'+str(srv.server_port)+'/')
  page.wait_for_function('window.lab?.data.liveMode&&!lab.data.busy',timeout=60000)
  page.select_option('#liveOpp','Attack');page.fill('#seed','2027');page.click('#newMatch');page.wait_for_function('lab.data.liveState.seed===2027&&!lab.data.busy')
  page.wait_for_timeout(1000)
  page.evaluate("""() => {window.samples=[];window.changes=0;const obs=new MutationObserver(m=>window.changes+=m.length);obs.observe(document.querySelector('main'),{subtree:true,attributes:true,childList:true,characterData:true});window.stopObs=()=>obs.disconnect();
    let go=true;window.stopSampling=()=>go=false;function watch(now){if(!go)return;const d=lab.data;window.samples.push([now,d.time,d.index,d.liveState.rally.rally,d.liveState.rally.strokes.length,d.busy,lab.cam.fov,lab.renderer.domElement.width,lab.renderer.domElement.height,lab.renderer.info.render.calls]);requestAnimationFrame(watch)}requestAnimationFrame(watch);
  }""")
  page.click('#play')
  page.wait_for_function('lab.data.index>=7||!lab.data.playing',timeout=90000)
  a=page.evaluate('()=>{stopSampling();stopObs();return {samples,changes,playing:lab.data.playing,score:lab.data.liveState.score,profile:lab.data.liveState.style_belief,telemetry:lab.data.perf}}')
  a['errors']=errors
  print(json.dumps(a,ensure_ascii=False))
  assert not errors,errors
  assert a['samples'][-1][2]>=7, 'eight-shot playback not reached'
  assert a['telemetry']['appended']>=7, a['telemetry']
  assert a['telemetry']['prefetches']>=7, a['telemetry']
  assert a['telemetry']['requestsReady']+a['telemetry']['lateWaits']>=7, a['telemetry']
  assert len({tuple(s[7:9]) for s in a['samples']})==1, 'canvas resized during playback'
  assert len({round(s[6],4) for s in a['samples']})==1, 'broadcast lens changed during playback'
  assert a['score']==[0,0], 'unexpected points in ongoing rally'
  browser.close()
 srv.shutdown();srv.server_close()
