"""Real Chromium/WebGL smoke test against running Gunicorn or local preview.
Run with ONLINE_TEST_URL=http://127.0.0.1:8015 python test_online_browser.py.
Requires pip install playwright and a Chromium browser.
"""
import json,os,time
from pathlib import Path
from playwright.sync_api import sync_playwright
URL=os.environ.get('ONLINE_TEST_URL','http://127.0.0.1:8015')
ARTIFACT=Path(os.environ.get('ONLINE_TEST_ARTIFACTS','online_build/browser-checks'));ARTIFACT.mkdir(parents=True,exist_ok=True)
out=[]
with sync_playwright() as p:
    browser=p.chromium.launch(executable_path=os.environ.get('CHROMIUM_PATH','/usr/bin/chromium'),args=['--no-sandbox','--use-gl=angle','--use-angle=swiftshader','--enable-unsafe-swiftshader','--disable-dev-shm-usage'])
    for viewport,mobile in [({'width':1440,'height':900},False),({'width':390,'height':844},True)]:
        ctx=browser.new_context(viewport=viewport,is_mobile=mobile,has_touch=mobile,device_scale_factor=2 if mobile else 1)
        page=ctx.new_page();errors=[];page.on('pageerror',lambda e:errors.append(str(e)));page.set_default_timeout(30000)
        page.goto(URL+'/home');page.wait_for_selector('h1')
        assert page.evaluate('document.documentElement.scrollWidth <= innerWidth + 2')
        page.screenshot(path=str(ARTIFACT/('mobile-home.png' if mobile else 'desktop-home.png')),full_page=False)
        page.goto(URL+'/')
        page.wait_for_function('window.lab?.data.liveMode&&!lab.data.busy',timeout=60000)
        assert page.evaluate('document.documentElement.scrollWidth <= innerWidth + 2'),page.evaluate('({scroll:document.documentElement.scrollWidth,inner:innerWidth})')
        v=page.evaluate('({quality:lab.data.quality, width:lab.renderer.domElement.width,height:lab.renderer.domElement.height,score:lab.data.liveState.score,resizes:lab.data.perf.canvasResizes,revision:lab.data.liveState.revision})')
        assert v['quality']==('smooth' if mobile else 'balanced')
        assert v['width']>0 and v['height']>0
        # One explicit next-stroke interaction, pause and verify update.
        page.evaluate("()=>{const s=document.getElementById('seek');s.value=1000;s.dispatchEvent(new Event('input',{bubbles:true}))}")
        page.click('#plus')
        page.wait_for_function('!lab.data.busy && lab.data.liveState.revision>=2')
        if page.evaluate('lab.data.playing'):page.click('#play')
        page.wait_for_timeout(250)
        v['played_revision']=page.evaluate('lab.data.liveState.revision')
        # Switch opponent while match remains active.
        page.select_option('#liveOpp','Control')
        page.wait_for_function('!lab.data.playing&&!lab.data.busy',timeout=30000)
        # Single touch drag plus two-finger zoom in emulated touch environment.
        if mobile:
            box=page.locator('#court').bounding_box()
            page.locator('#court').scroll_into_view_if_needed()
            box=page.locator('#court').bounding_box();x=box['x']+box['width']/2;y=box['y']+box['height']/2
            session=ctx.new_cdp_session(page)
            session.send('Input.dispatchTouchEvent',{'type':'touchStart','touchPoints':[{'x':x-35,'y':y,'id':1},{'x':x+35,'y':y,'id':2}]})
            session.send('Input.dispatchTouchEvent',{'type':'touchMove','touchPoints':[{'x':x-65,'y':y,'id':1},{'x':x+65,'y':y,'id':2}]})
            session.send('Input.dispatchTouchEvent',{'type':'touchEnd','touchPoints':[]})
            page.wait_for_timeout(300)
            assert page.evaluate('lab.data.mode==="free"')
            v['touch_zoom']=True
        page.screenshot(path=str(ARTIFACT/('mobile-live.png' if mobile else 'desktop-live.png')),full_page=True)
        assert not errors,errors
        v.update(viewport=viewport,mobile=mobile,errors=errors,no_horizontal_overflow=True)
        out.append(v)
        page.goto(URL+'/lab');page.wait_for_selector('#run')
        assert page.evaluate('document.documentElement.scrollWidth <= innerWidth+2')
        if not mobile:
            page.select_option('#games','1');page.click('#run')
            page.wait_for_function('!document.getElementById("results").hidden',timeout=25000)
            assert page.locator('#rows tr').count()==2
            v['mini_experiment_ui']=True
        page.goto(URL+'/review/online-example');page.wait_for_selector('#kpis .panel',state='attached')
        assert page.evaluate('document.documentElement.scrollWidth <= innerWidth+2')
        assert not errors,errors
        ctx.close()
    browser.close()
print(json.dumps({'status':'PASS','browser':'Chromium / software WebGL, emulated viewports','checks':out},ensure_ascii=False,indent=2))
