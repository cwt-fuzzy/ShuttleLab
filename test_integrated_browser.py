"""Optional browser acceptance: lab -> advisor deployment -> WebGL playback -> export."""
import json,os,tempfile,threading
from pathlib import Path
from playwright.sync_api import sync_playwright
from werkzeug.serving import make_server
from lab_server import create_app
def main():
    with tempfile.TemporaryDirectory() as d:
        tmp=Path(d);server=make_server('127.0.0.1',0,create_app(job_dir=tmp/'lab',sens_dir=tmp/'sens',archive_dir=tmp/'archive'),threaded=True)
        threading.Thread(target=server.serve_forever,daemon=True).start()
        url=f'http://127.0.0.1:{server.server_port}'
        try:
            with sync_playwright() as p:
                b=p.chromium.launch(executable_path=os.getenv('CHROMIUM_PATH'),args=['--no-sandbox','--use-gl=angle','--use-angle=swiftshader','--enable-unsafe-swiftshader','--disable-dev-shm-usage'])
                page=b.new_page(viewport={'width':1440,'height':900},accept_downloads=True)
                errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
                page.goto(url+'/lab');page.wait_for_function("document.querySelector('#validKpi').textContent==='1,500'")
                page.locator('#advisorLink').click();page.wait_for_function("document.querySelectorAll('#recCards button').length===3")
                assert page.locator('#deployGo').is_disabled()
                page.select_option('#deployMode','replay');page.select_option('#replaySeed','2027');page.check('#deployAck')
                assert page.locator('#deployGo').is_enabled()
                if os.getenv('SCREENSHOT_DIR'):page.screenshot(path=os.path.join(os.environ['SCREENSHOT_DIR'],'deploy.png'))
                page.click('#deployGo');page.wait_for_function("window.lab?.data.liveMode&&!lab.data.busy",timeout=45000)
                assert page.locator('#deploymentBar').is_visible() and page.locator('#policy').is_disabled()
                assert page.evaluate("lab.data.liveState.seed===2027 && lab.data.liveState.initial_server===2 && lab.data.liveState.rally.strokes[0].decision_evidence.method==='same_live_rollouts'")
                assert '九种战术' in page.locator('#liveDetailBody').text_content()
                page.locator('#decisionDetail summary').click()
                if os.getenv('SCREENSHOT_DIR'):page.screenshot(path=os.path.join(os.environ['SCREENSHOT_DIR'],'live.png'))
                page.select_option('#rate','2');page.click('#plus')
                page.wait_for_function('!lab.data.playing&&lab.data.time>0',timeout=45000)
                page.click('#plus');page.wait_for_function('lab.data.liveState.total_shots===2&&!lab.data.playing&&!lab.data.busy',timeout=45000)
                assert page.evaluate('lab.data.series[1].s.type===lab.data.liveState.rally.strokes[0].sampled_next_type')
                rev=page.evaluate('lab.data.liveState.revision');sid=page.evaluate('lab.data.liveState.session')
                page.reload();page.wait_for_function('window.lab?.data.liveMode&&!lab.data.busy',timeout=45000)
                assert page.evaluate('lab.data.liveState.revision')==rev and page.evaluate('lab.data.liveState.session')==sid
                with page.expect_download() as di:page.click('#saveTrace')
                trace=json.loads(di.value.path().read_text())
                assert trace['deployment']['mode']=='replay' and trace['rallies'][0]['strokes'][0]['decision_evidence']['method']=='same_live_rollouts'
                page.click('#newMatch');page.wait_for_function('lab.data.liveMode&&!lab.data.busy&&!lab.data.liveState.deployment',timeout=45000)
                assert page.locator('#policy').is_enabled() and page.locator('#deploymentBar').is_hidden()
                assert not errors,errors
                b.close()
        finally:server.shutdown();server.server_close()
    print('PASS: lab-to-advisor, deploy UI, WebGL, actual stroke animation, reload, trace export, return to free match',flush=True)
if __name__=='__main__':main()
