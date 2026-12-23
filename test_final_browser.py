"""Real Chromium regression for model-driven final landing, scoreboard and online UI."""
import os,tempfile,threading,logging,json
from pathlib import Path
from playwright.sync_api import sync_playwright
from werkzeug.serving import make_server
from lab_server import create_app

def main():
    logging.getLogger('werkzeug').setLevel(logging.ERROR)
    out=Path('results_v2_final')
    with tempfile.TemporaryDirectory() as d:
        tmp=Path(d); app=create_app(archive_dir=tmp/'archive',job_dir=tmp/'lab',sens_dir=tmp/'sens')
        server=make_server('127.0.0.1',0,app,threaded=True)
        threading.Thread(target=server.serve_forever,daemon=True).start()
        base=f'http://127.0.0.1:{server.server_port}'
        try:
            c=app.test_client(); matches=c.get('/api/review/online-example/animation').json['rallies']
            covered={}
            for i,r in enumerate(matches):
                covered.setdefault((r['strokes'][-1]['hitter'],r['winner']),i)
            assert len(covered)==4
            with sync_playwright() as p:
                b=p.chromium.launch(executable_path=os.getenv('CHROMIUM_PATH'),args=['--no-sandbox','--use-gl=angle','--use-angle=swiftshader','--enable-unsafe-swiftshader','--disable-dev-shm-usage'])
                page=b.new_page(viewport={'width':1440,'height':940})
                errors=[];page.on('pageerror',lambda e:(print(e,flush=True),errors.append(str(e))));page.on("console",lambda msg:print(msg.text,flush=True) if msg.type=="error" else None)
                def shot(k):
                    if os.getenv('SCREENSHOT_DIR'):page.screenshot(path=os.path.join(os.environ['SCREENSHOT_DIR'],k+'.png'))
                page.goto(base+'/?review=online-example&r=1&j=1')
                page.wait_for_function("window.lab?.data.game===3 && !lab.data.liveMode",timeout=45000)
                for (h,w),ri in covered.items():
                    r=matches[ri];page.evaluate('(i)=>{lab.load(i);lab.jump(lab.data.series.at(-1).end-.025)}',ri)
                    page.wait_for_timeout(250)
                    page.wait_for_function("s=>['score1','score2'].every((i,j)=>+document.getElementById(i).textContent===s[j])",arg=r['score_before'],timeout=12000)
                    assert page.evaluate("!document.getElementById('point').hidden")==False
                    assert page.evaluate("()=>{const q=lab.data.series.at(-1).b;return Math.abs(q.x)>2.59||Math.abs(q.z)>6.7}")== (h!=w)
                    page.evaluate('lab.jump(lab.data.series.at(-1).end+.2)')
                    page.wait_for_timeout(250)
                    page.wait_for_function("s=>['score1','score2'].every((i,j)=>+document.getElementById(i).textContent===s[j])",arg=r['score_after'],timeout=12000)
                    assert page.locator('#point').get_attribute('data-team')==str(w)
                    assert page.locator('#scoreRow'+str(w)).evaluate("e=>e.classList.contains('scored')")
                    if not r['point_award']['game_over']:assert page.locator('#serve'+str(w)).evaluate("e=>e.classList.contains('on')")
                    if h==1 and w==2:shot('P1_out_P2_point')
                    page.evaluate('lab.jump(lab.data.series.at(-1).end-.04)')
                    page.wait_for_timeout(200)
                    page.wait_for_function("s=>['score1','score2'].every((i,j)=>+document.getElementById(i).textContent===s[j])",arg=r['score_before'],timeout=12000)
                    page.evaluate('lab.jump(lab.data.series.at(-1).end+.3)')
                    page.wait_for_timeout(200)
                    page.wait_for_function("s=>['score1','score2'].every((i,j)=>+document.getElementById(i).textContent===s[j])",arg=r['score_after'],timeout=12000)
                # Join an actual online engine-driven game after P2 observations.
                s=c.post('/api/match',json={'seed':2027,'initial_server':2,'opponent_model':'infer','config':{'opponent':'Attack','policy':'Adaptive','budget':512}}).json
                sid=s['session']
                for _ in range(300):
                    if s['rally'].get('winner') and s['rally']['point_award']['winner']==2 and s['rally']['point_award']['last_hitter']==1 and s['observations']>=2:break
                    s=c.post('/api/match/'+sid,json={'revision':s['revision'],'action':'step' if s['pending'] else 'next','config':{'opponent':'Attack','policy':'Adaptive','budget':512}}).json
                else:raise AssertionError('no P1 error fixture')
                page.goto(base+'/?session='+sid);page.wait_for_function('window.lab?.data.liveMode&&!lab.data.busy',timeout=45000)
                page.evaluate('lab.jump(lab.data.series.at(-1).end+.2)');page.wait_for_timeout(300)
                page.wait_for_function("document.getElementById('point').dataset.team==='2'&&!document.getElementById('point').hidden",timeout=15000)
                page.wait_for_function("s=>['score1','score2'].every((i,j)=>+document.getElementById(i).textContent===s[j])",arg=s['score'],timeout=12000)
                assert '次应答观测' in page.inner_text('#profileCount')
                assert page.locator('#profileBars .item').count()==3
                shot('live_online')
                page.goto(base+'/review/switch-example');page.wait_for_selector('#beliefChart svg');assert '在线识别' in page.inner_text('#meta');shot('style_switch_review')
                page.goto(base+'/validation');page.wait_for_selector('#detailRows tr');shot('validation')
                assert not errors,errors
                b.close()
            result={'status':'PASS','chromium_cases':len(covered),'live_join_score':s['score'],'live_opponent_observations':s['observations'],'checks':['真实 WebGL 四类末拍，加分前后与回放','P1 末拍失误，P2 得分和下一发球方','真实后端自由对局与在线风格概率','中途风格切换赛后复核页面','系统验证页面']}
            (out/'browser_checks.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf8')
            print(result)
        finally:server.shutdown();server.server_close()
if __name__=='__main__':main()
