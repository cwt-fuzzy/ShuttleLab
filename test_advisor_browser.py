"""Optional Playwright browser tests (install chromium and playwright first)."""
import os,tempfile,threading
from pathlib import Path
from werkzeug.serving import make_server
from playwright.sync_api import sync_playwright
from lab_server import create_app
def main():
    with tempfile.TemporaryDirectory() as d:
        a=create_app(job_dir=Path(d)/'lab',sens_dir=Path(d)/'sens')
        server=make_server('127.0.0.1',0,a,threaded=True)
        threading.Thread(target=server.serve_forever,daemon=True).start()
        base=f'http://127.0.0.1:{server.server_port}'
        try:
            with sync_playwright() as p:
                kwargs={'args':['--no-sandbox','--disable-dev-shm-usage']}
                if os.getenv('CHROMIUM_PATH'):kwargs['executable_path']=os.environ['CHROMIUM_PATH']
                b=p.chromium.launch(**kwargs)
                page=b.new_page(viewport={'width':1440,'height':900},accept_downloads=True)
                errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
                page.goto(base+'/lab')
                page.wait_for_function("document.querySelector('#validKpi').textContent==='1,500'")
                page.locator('#advisorLink').click()
                page.wait_for_function("document.querySelectorAll('#recCards button').length===3")
                assert page.locator('#recChart svg').count()==1
                page.locator('#recCards button[data-opp="Attack"]').click()
                assert '进攻型' in page.locator('#rankSubtitle').inner_text()
                with page.expect_download() as di:page.locator('#recJson').click()
                assert di.value.suggested_filename.endswith('.json')
                if os.getenv('SCREENSHOT_DIR'):page.screenshot(path=str(Path(os.environ['SCREENSHOT_DIR'])/'rec.png'),full_page=True)
                page.locator('#goExplain').click()
                page.wait_for_function("document.querySelector('#candidateChart svg')!==null && document.querySelector('#expRun').disabled===false")
                assert page.locator('#predChart svg').count()==1
                branch=page.locator('#predChart [data-branch="LIFT"]')
                if branch.count():
                    branch.click();page.wait_for_function("document.querySelector('#branchContext').textContent.includes('挑球')")
                page.locator('#expBudget').select_option('128');page.locator('#expRun').click()
                page.wait_for_function("document.querySelector('#expRun').disabled===false")
                with page.expect_download() as di:page.locator('#expJSON').click()
                assert di.value.suggested_filename.endswith('.json')
                if os.getenv('SCREENSHOT_DIR'):page.screenshot(path=str(Path(os.environ['SCREENSHOT_DIR'])/'exp.png'),full_page=True)
                page.locator('[data-tab="sensitivity"]').click()
                page.wait_for_function("document.querySelector('#sensN').textContent==='360'")
                assert page.locator('#styleChart svg').count()==1
                if os.getenv('SCREENSHOT_DIR'):page.screenshot(path=str(Path(os.environ['SCREENSHOT_DIR'])/'sens.png'),full_page=True)
                with page.expect_download() as di:page.locator('[data-svg="styleChart"]').click()
                assert di.value.suggested_filename.endswith('.svg')
                page.locator('#sensGames').fill('2');page.locator('#sensRepeats').select_option('2');page.locator('#sensStart').click()
                page.wait_for_function("document.querySelector('#sensN').textContent==='24' && document.querySelector('#sensStatus').textContent==='实验完成'",timeout=45000)
                page.reload();page.wait_for_function("document.querySelector('#sensN').textContent==='24'")
                page.locator('#sensRef').click();page.wait_for_function("document.querySelector('#sensN').textContent==='360'")
                for width in [390,900,1440,1920]:
                    page.set_viewport_size({'width':width,'height':900})
                    for tab in ['recommend','sensitivity','explanation']:
                        page.locator('[data-tab="'+tab+'"]').click()
                        assert page.evaluate('document.documentElement.scrollWidth <= window.innerWidth+1'),(width,tab)
                assert not errors,errors
                b.close()
        finally:server.shutdown()
    print('PASS: 4AB link, recommendation selection, interactive prediction branch, sensitivity runtime, persistence, chart/data export, responsive tabs.')
if __name__=='__main__':main()
