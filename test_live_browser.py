from playwright.sync_api import sync_playwright
import json, os, threading
from werkzeug.serving import make_server
from live_server import create_app
from build_live import build
build()
server=make_server("127.0.0.1",0,create_app(),threaded=True)
thread=threading.Thread(target=server.serve_forever,daemon=True)
thread.start()
url=f"http://127.0.0.1:{server.server_port}/"
with sync_playwright() as p:
 b=p.chromium.launch(executable_path=os.environ.get('CHROMIUM_PATH'),args=['--no-sandbox','--use-gl=angle','--use-angle=swiftshader','--enable-unsafe-swiftshader','--disable-dev-shm-usage'])
 page=b.new_page(viewport={'width':1440,'height':900},accept_downloads=True)
 errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
 page.goto(url);page.wait_for_function('lab.data.liveMode&&!lab.data.busy',timeout=45000)
 page.fill('#seed','4');page.select_option('#budget','128');page.click('#newMatch')
 page.wait_for_function('lab.data.liveState.seed===4&&!lab.data.busy')
 page.select_option('#rate','2')
 # Advance first and second strokes through the actual UI.
 page.click('#plus');page.wait_for_function('!lab.data.playing&&lab.data.time>0',timeout=45000)
 page.click('#plus');page.wait_for_function('lab.data.liveState.total_shots===2&&!lab.data.playing&&!lab.data.busy',timeout=45000)
 assert page.locator('#score1').inner_text()=='1' and page.locator('#score2').inner_text()=='0'
 assert page.locator('#point').is_visible()
 assert page.locator('#next').is_enabled()
 print('terminal score',page.locator('#point').inner_text(),flush=True)
 # Check exact racket contact and net crossings for all committed live strokes.
 print(page.evaluate("""()=>{
 let {series,liveState}=lab.data,err=0,clearance=99,continuity=0;
 for(let i=0;i<liveState.rally.strokes.length;i++){
 let e=series[i];lab.place(lab.W.players[e.h-1],e.h,e.start);
 err=Math.max(err,lab.W.players[e.h-1].getRacketCenter().distanceTo(e.a));
 if(i)continuity=Math.max(continuity,series[i-1].b.distanceTo(e.a));
 let lo=0,hi=1;for(let k=0;k<40;k++){let m=(lo+hi)/2;if(e.path(m).z*e.a.z>0)lo=m;else hi=m}
 clearance=Math.min(clearance,e.path(hi).y-1.55)}
 if(err>1e-7||continuity>1e-7||clearance<=0)throw Error('geometry failed');
 return {err,clearance,continuity}
 }"""),flush=True)
 page.click('#next');page.wait_for_function('lab.data.liveState.rally.rally===2&&!lab.data.busy');assert page.evaluate('lab.data.liveState.rally.server===1')
 print('next rally',page.evaluate('lab.data.liveState.rally.score_before'),flush=True)
 with page.expect_download() as info:page.click('#saveTrace')
 download=info.value
 data=json.loads(download.path().read_text())
 assert data['rallies'][0]['winner']==1 and data['rallies'][0]['score_after']==[1,0]
 print('export',download.suggested_filename,flush=True)
 # Check that scrubbing never advances server revision.
 rev=page.evaluate('lab.data.liveState.revision')
 page.locator('#seek').evaluate("(e)=>{e.value=500;e.dispatchEvent(new Event('input'))}")
 page.wait_for_timeout(300)
 assert page.evaluate('lab.data.liveState.revision')==rev
 assert not errors,errors
 b.close()
server.shutdown()
print('PASS: live browser integration')
