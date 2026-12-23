"""Optional Chromium integration test. No user archives are touched."""
import os,tempfile,threading,logging
from pathlib import Path
from playwright.sync_api import sync_playwright
from werkzeug.serving import make_server
from lab_server import create_app
def main():
    logging.getLogger('werkzeug').setLevel(logging.ERROR)
    with tempfile.TemporaryDirectory() as d:
        tmp=Path(d);app=create_app(archive_dir=tmp/'saved',job_dir=tmp/'lab',sens_dir=tmp/'sens')
        server=make_server('127.0.0.1',0,app,threaded=True)
        threading.Thread(target=server.serve_forever,daemon=True).start()
        base=f'http://127.0.0.1:{server.server_port}'
        try:
            with sync_playwright() as p:
                b=p.chromium.launch(executable_path=os.getenv('CHROMIUM_PATH'),args=['--no-sandbox','--use-gl=angle','--use-angle=swiftshader','--enable-unsafe-swiftshader','--disable-dev-shm-usage'])
                page=b.new_page(viewport={'width':1440,'height':940},accept_downloads=True)
                errors=[];page.on('pageerror',lambda e:(print(e,flush=True),errors.append(str(e))))
                page.on('dialog',lambda dialog:dialog.accept())
                def shot(k):
                    if os.getenv('SCREENSHOT_DIR'):page.screenshot(path=os.path.join(os.environ['SCREENSHOT_DIR'],k+'.png'))
                for path,label in [('/home','home'),('/report/experiment/reference','batch'),('/review/example','review')]:
                    page.goto(base+path);page.wait_for_timeout(550);shot(label)
                    assert not errors,errors
                    if label=='home':assert page.locator('#arena').is_visible()
                    if label=='batch':assert page.locator('#raw tbody tr').count()==15
                    if label!='home':
                        with page.expect_download() as di:page.locator('a[href*="download"]').first.click()
                        path=tmp/(label+'.html');di.value.save_as(path)
                        other=b.new_page();other.on('pageerror',lambda e:errors.append(str(e)));other.goto(path.as_uri())
                        assert other.locator('#kpis strong').count()==4
                        assert not errors,errors
                        other.close()
                page.locator('#keys button').nth(1).click();assert '第 21 回合' in page.inner_text('#rtitle')
                page.locator('#shots button').nth(2).click()
                page.click('#replay');page.wait_for_function("window.lab?.data.game===3",timeout=45000)
                assert page.evaluate('lab.data.ri===20 && lab.data.series[2].start===lab.data.time && !lab.data.liveMode')
                page.wait_for_timeout(400);shot('replay')
                page.goto(base+'/');page.wait_for_function('window.lab?.data.liveMode&&!lab.data.busy',timeout=45000)
                page.select_option('#budget','128')
                page.click('#fast');page.wait_for_url('**/review/**',timeout=60000)
                page.wait_for_selector('#kpis strong')
                assert '自由对局' in page.inner_text('#meta') and page.locator('#ledger tbody tr').count()>=21
                page.goto(base+'/home');assert page.locator('tbody tr').count()>=2
                page.set_input_files('#file',str(Path('results_v2_integrated/example_deployed_trace.json').resolve()))
                page.wait_for_url('**/review/**');page.wait_for_selector('#kpis strong')
                page.set_viewport_size({'width':390,'height':844});shot('mobile')
                assert page.evaluate('document.documentElement.scrollWidth<=innerWidth')
                assert not errors,errors
                print('PASS browser: navigation, downloaded reports offline, shot selection, WebGL archive replay, fast finish, free archive, file import and mobile layout')
                b.close()
        finally:server.shutdown();server.server_close()
if __name__=='__main__':main()
