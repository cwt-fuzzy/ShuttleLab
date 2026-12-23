"""Optional browser checks. pip install playwright; playwright install chromium."""
import os,tempfile,threading
from pathlib import Path
from werkzeug.serving import make_server
from playwright.sync_api import sync_playwright
from lab_server import create_app
def main():
    with tempfile.TemporaryDirectory() as d:
        app=create_app(job_dir=d)
        server=make_server('127.0.0.1',0,app,threaded=True)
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
                assert page.locator('#matrix button').count()==15
                assert page.locator('#winChart svg').count()==1 and page.locator('#deltaChart svg').count()==1 and page.locator('#histChart svg').count()==1
                page.locator('#matrix button[data-group="Attack|Control"]').click()
                assert page.locator('#oppFilter').input_value()=='Attack' and page.locator('#policyFilter').input_value()=='Control'
                page.locator('#baseFilter').select_option('Attack')
                assert '相对 固定进攻' in page.locator('#deltaChart svg').get_attribute('aria-label')
                with page.expect_download() as download:page.locator('[data-svg="winChart"]').click()
                assert download.value.suggested_filename.endswith('.svg')
                with page.expect_download() as download:page.locator('#csvBtn').click()
                assert download.value.suggested_filename.endswith('.csv')
                page.locator('#oppFilter').select_option('Balanced');page.locator('#policyFilter').select_option('Adaptive');page.locator('#baseFilter').select_option('Markov')
                if os.getenv('SCREENSHOT_PATH'):page.screenshot(path=os.environ['SCREENSHOT_PATH'],full_page=True)
                # Small real experiment
                for field in ['input[name=opponent]','input[name=policy]']:
                    for cb in page.locator(field).all():cb.uncheck()
                page.locator('[name=opponent][value=Balanced]').check()
                page.locator('[name=policy][value=Markov]').check()
                page.locator('[name=policy][value=Adaptive]').check()
                page.locator('#games').fill('2')
                page.locator('#budget').select_option('128')
                page.locator('#startBtn').click()
                page.wait_for_function("document.querySelector('#statusTitle').textContent==='实验完成' && document.querySelector('#validKpi').textContent==='4'",timeout=30000)
                assert page.locator('#matrix button').count()==2
                page.reload();page.wait_for_function("document.querySelector('#validKpi').textContent==='4'")
                page.locator('#referenceBtn').click();page.wait_for_function("document.querySelector('#validKpi').textContent==='1,500'")
                for width in [390,900,1920]:
                    page.set_viewport_size({'width':width,'height':900})
                    assert page.evaluate('document.documentElement.scrollWidth <= window.innerWidth+1'),width
                assert not errors,errors
                b.close()
        finally:server.shutdown()
    print('PASS: browser reference, charts, selection, real new experiment, reload, export, 390/900/1440/1920px responsive.')
if __name__=='__main__':main()
