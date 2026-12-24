"""ShuttleLab Online 5A–5C: isolated transient demo; never mounts local admin/job APIs."""
import os
# Limit native BLAS threads before importing numpy; Render configuration also sets these.
for var in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS'):
    os.environ.setdefault(var,'1')
from collections import OrderedDict
from dataclasses import dataclass
from datetime import timedelta
from functools import wraps
from pathlib import Path
from threading import BoundedSemaphore
import json, secrets, time
from urllib.parse import urlsplit

from flask import Flask, request, session, jsonify, send_file, Response, render_template_string, redirect, abort
from werkzeug.exceptions import HTTPException
from decision_engine import Engine, STYLES
from live_engine import LiveMatch, config_of
from lab_engine import run_experiment, summarize, validate_config, Cancelled
from advisor_engine import recommend
from postmatch import analyse

ROOT=Path(__file__).resolve().parent
BUILD=ROOT/'online_build'
SRC=ROOT/'online_src'
PLATFORM=ROOT/'platform_src'
CLOUD_BUDGETS=(128,512)
MAX_MATCHES=8
PER_BROWSER=2
TTL_SECONDS=30*60
MAX_SHOTS=1200
CHUNK=24
BATCH_SECONDS=15
EXAMPLES={'online-example':ROOT/'results_v2_final'/'online_example.json',
          'switch-example':ROOT/'results_v2_final'/'switch_example.json',
          'example':ROOT/'results_v2_integrated'/'example_deployed_trace.json'}
ASSETS={'data.js','three.min.js','arena.js','adjudication.js','replay.js','mobile.css','THREE_LICENSE.txt'}

@dataclass
class Record:
    owner:str
    match:LiveMatch
    touched:float
    tokens:float=12.0
    token_time:float=0.0

def create_app(engine=None, *, clock=time.monotonic, ttl=TTL_SECONDS, capacity=MAX_MATCHES, max_shots=MAX_SHOTS):
    if not (BUILD/'live.html').exists():
        from build_online import build
        build()
    e=engine or Engine()
    secure=os.environ.get('ONLINE_HTTPS')=='1'
    secret=os.environ.get('ONLINE_SECRET')
    if secure and not secret:
        raise RuntimeError('ONLINE_SECRET must be configured on HTTPS deployment')
    app=Flask(__name__,static_folder=None)
    app.config.update(SECRET_KEY=secret or secrets.token_hex(32),
        SESSION_COOKIE_NAME='shuttlelab_online',SESSION_COOKIE_HTTPONLY=True,
        SESSION_COOKIE_SECURE=secure,SESSION_COOKIE_SAMESITE='Strict',
        PERMANENT_SESSION_LIFETIME=timedelta(hours=8),SESSION_REFRESH_EACH_REQUEST=False,
        MAX_CONTENT_LENGTH=4096)
    app.json.sort_keys=False
    records=OrderedDict()
    # Serialize expensive operations across clients; fail immediately instead of unbounded queue.
    compute=BoundedSemaphore(1)
    app.extensions['online_records']=records
    app.extensions['online_compute']=compute

    def gated(fn):
        @wraps(fn)
        def view(*a,**kw):
            if not compute.acquire(blocking=False):
                return jsonify(error='云端繁忙，请稍后重试'),503,{'Retry-After':'2'}
            try:
                now=clock()
                for sid in list(records):
                    if now-records[sid].touched>=ttl: del records[sid]
                return fn(*a,**kw)
            finally: compute.release()
        return view

    def owner(create=False):
        token=session.get('owner')
        if not isinstance(token,str) or len(token)!=48:
            if not create:return None
            token=secrets.token_hex(24)
            session.clear();session['owner']=token;session.permanent=True
        return token

    def get_record(sid):
        r=records.get(sid)
        if r is None or r.owner!=owner():abort(404,description='会话不存在或已过期，请新建对局')
        r.touched=clock()
        records.move_to_end(sid)
        return r

    def payload():
        if not request.is_json:abort(415,description='需要 application/json')
        data=request.get_json(silent=True)
        if not isinstance(data,dict):raise ValueError('需要 JSON 对象')
        return data

    def config(raw,prior=None):
        c=config_of(raw,prior)
        if c['budget'] not in CLOUD_BUDGETS:raise ValueError('云端搜索预算仅支持 128 或 512')
        return c

    def public(m,sid):
        return dict(session=sid,**m.snapshot())

    def archive(m,sid):
        if m.game_over and not m.invalid_reason:m.archive=sid+'.json'

    def advance(m,c):
        m.advance(c)
        if m.total_shots>=max_shots and not m.game_over:
            # A resource-limit termination is never converted into a win/point.
            m.invalid_reason='online_shot_limit';m.pending=None

    def trace(sid):
        if sid in EXAMPLES:
            return json.loads(EXAMPLES[sid].read_text(encoding='utf8'))
        r=get_record(sid)
        if not r.match.game_over or r.match.invalid_reason:
            raise ValueError('只有完整有效比赛才能生成赛后报告；可先导出逐拍记录')
        return r.match.export()

    def attach(data,name):
        return Response(json.dumps(data,ensure_ascii=False,indent=2,allow_nan=False),
          mimetype='application/json',headers={'Content-Disposition':'attachment; filename='+name})

    nav=(SRC/'nav.html').read_text(encoding='utf8')
    css=(PLATFORM/'platform.css').read_text(encoding='utf8')+(SRC/'panel.css').read_text(encoding='utf8')
    def page(file,**ctx):
        return render_template_string((SRC/file).read_text(encoding='utf8'),nav=nav,css=css,**ctx)
    def research_page(template,**ctx):
        tpl=(PLATFORM/(template+'.html')).read_text(encoding='utf8')
        tpl=tpl.replace('/advisor?source=','/research?source=').replace('ShuttleLab V2 · 4E','ShuttleLab Online · V2 model')
        return render_template_string(tpl,nav=nav,css=css,js=(PLATFORM/(template+'.js')).read_text(encoding='utf8'),**ctx)
    def html_download(body,name):
        return Response(body,mimetype='text/html',headers={'Content-Disposition':'attachment; filename='+name+'.html'})
    def verified(path):
        d=json.loads(path.read_text(encoding='utf8'))
        if d.get('kernel_sha256')!=e.digest:raise RuntimeError('Reference/kernel mismatch')
        return d
    reference=verified(ROOT/'results_v2_lab'/'reference.json')
    sensitivity=verified(ROOT/'results_v2_advisor'/'sensitivity_reference.json')
    validation=verified(ROOT/'results_v2_final'/'validation.json')

    @app.before_request
    def origin_guard():
        if request.method=='POST':
            origin=request.headers.get('Origin')
            if origin:
                o=urlsplit(origin)
                if o.scheme not in ('http','https') or o.netloc.lower()!=request.host.lower():
                    abort(403,description='拒绝跨站请求')
            if request.headers.get('Sec-Fetch-Site')=='cross-site':abort(403,description='拒绝跨站请求')

    @app.after_request
    def headers(r):
        r.headers['X-Content-Type-Options']='nosniff'
        r.headers['X-Frame-Options']='DENY'
        r.headers['Referrer-Policy']='same-origin'
        r.headers['Permissions-Policy']='camera=(), microphone=(), geolocation=()'
        if not request.path.startswith('/online-assets/') and not request.path.startswith('/scene/'):
            r.headers['Cache-Control']='no-store'
        return r

    @app.errorhandler(ValueError)
    def bad(exc):return jsonify(error=str(exc)),400
    @app.errorhandler(HTTPException)
    def http(exc):return jsonify(error=exc.description),exc.code

    @app.get('/api/health')
    def health():
        return jsonify(status='ok',mode='online',model_states=e.ns,kernel_sha256=e.digest,
                       budgets=CLOUD_BUDGETS,session_ttl_seconds=ttl,max_matches=capacity)

    @app.get('/online-assets/<name>')
    @app.get('/scene/<name>')
    def asset(name):
        if name not in ASSETS:abort(404)
        return send_file(BUILD/name,conditional=True,max_age=3600)

    @app.get('/hero-image')
    def hero_image():return send_file(ROOT/'docs/assets/live-3d.webp',conditional=True,max_age=3600)

    @app.get('/')
    def live():
        owner(True)
        return send_file(BUILD/'live.html',mimetype='text/html')

    @app.get('/home')
    @gated
    def home():
        token=owner(True)
        items=[]
        for sid,r in reversed(records.items()):
            if r.owner==token:
                m=r.match
                items.append(dict(id=sid,seed=m.seed,score=m.score,shots=m.total_shots,valid=m.game_over and not m.invalid_reason,
                                  invalid=m.invalid_reason,ended=m.game_over))
        return page('home.html',items=items,states=e.ns,ttl=ttl//60,capacity=capacity,max_shots=max_shots)

    @app.post('/api/match')
    @gated
    def create():
        d=payload()
        if set(d)-{'seed','config','initial_server','opponent_model'}:raise ValueError('未知配置字段')
        c=config(d.get('config',{}),{'opponent':'Balanced','policy':'Adaptive','budget':128})
        # Validate everything before evicting an old match.
        m=LiveMatch(e,d.get('seed',2026),c,initial_server=d.get('initial_server',1),opponent_model=d.get('opponent_model','infer'))
        token=owner(True)
        own=[sid for sid,r in records.items() if r.owner==token]
        if len(own)>=PER_BROWSER:
            del records[own[0]]
        elif len(records)>=capacity:
            return jsonify(error='体验名额已满，请稍后重试；已有比赛不受影响'),503,{'Retry-After':'10'}
        sid=secrets.token_hex(16)
        records[sid]=Record(token,m,clock())
        return jsonify(public(m,sid)),201

    @app.route('/api/match/<sid>',methods=['GET','POST'])
    @gated
    def match(sid):
        r=get_record(sid);m=r.match
        if request.method=='GET':return jsonify(public(m,sid))
        d=payload()
        if set(d)-{'revision','action','config'}:raise ValueError('未知动作字段')
        if type(d.get('revision')) is not int or d['revision']!=m.revision:
            return jsonify(error='旧修订号，先同步状态再继续',**public(m,sid)),409
        c=config(d.get('config',{}),m.config)
        action=d.get('action')
        if action not in ('step','next','finish'):raise ValueError('不支持的动作')
        if m.game_over:raise ValueError('比赛已经结束')
        # Prevent runaway request loops while allowing normal animation prefetch.
        now=clock()
        r.tokens=min(12.,r.tokens+max(0.,now-r.token_time)*8.)
        r.token_time=now
        if r.tokens<1.:
            return jsonify(error='请求过快，请稍后继续'),429,{'Retry-After':'1'}
        r.tokens-=1.
        if action=='step':advance(m,c)
        elif action=='next':m.next_rally()
        else:
            for _ in range(CHUNK):
                if m.game_over:break
                if m.pending is None:m.next_rally()
                else:advance(m,c)
        archive(m,sid)
        return jsonify(public(m,sid))

    @app.get('/api/match/<sid>/export')
    @gated
    def export(sid):return attach(get_record(sid).match.export(),'ShuttleLab_online_trace.json')

    @app.get('/api/review/<sid>/trace')
    @gated
    def review_trace(sid):return attach(trace(sid),'ShuttleLab_match.json')

    @app.get('/api/review/<sid>')
    @gated
    def review_data(sid):return jsonify(analyse(e,trace(sid)))

    @app.get('/review')
    @gated
    def review_default():
        token=owner()
        sid=next((sid for sid,r in reversed(records.items()) if r.owner==token and r.match.archive),'online-example')
        return redirect('/review/'+sid)

    @app.get('/review/<sid>')
    @gated
    def review(sid):
        data=analyse(e,trace(sid));portable='download' in request.args
        body=research_page('review',a=data,sid=sid,portable=portable)
        return html_download(body,'ShuttleLab_match_report') if portable else body

    @app.get('/api/review/<sid>/animation')
    @gated
    def review_animation(sid):
        a=analyse(e,trace(sid));rs=[]
        for r in a['rows']:
            seq=[]
            for x in r['shots']:
                s=dict(stroke=x['j'],hitter=x['h'],type=x['k'],sampled_metadata=dict(zone=x['zone']))
                if 'point_award' in x:s['point_award']=x['point_award']
                if 'probs' in x:
                    s['executed_next_distribution']=dict(zip(a['labels'],x.get('executed_probs',x['probs'])))
                    if x['h']==1:s['opponent_prediction']=dict(zip(a['labels'],x['probs']))
                    elif 'decision' in x:
                        d=x['decision'];s['decision']=dict(selected_strategy=d['pick'],candidate_win_probability=dict(zip(a['candidates'],d['mc'])))
                    else:s['fixed_policy']=x['policy']
                seq.append(s)
            rs.append(dict(strokes=seq,server=r['server'],score_before=r['before'],score_after=r['score'],winner=r['winner'],point_award=seq[-1]['point_award']))
        return jsonify(rallies=rs)

    @app.get('/lab')
    def lab():return page('lab.html',opponents=STYLES)

    @app.post('/api/online/experiment')
    @gated
    def experiment():
        d=payload()
        if set(d)!={'opponent','games','seed'}:raise ValueError('需要 opponent、games 和 seed')
        n=d['games']
        if type(n) is not int or not 1<=n<=3 or d['opponent'] not in STYLES:
            raise ValueError('每个策略仅支持 1–3 局、一个对手风格')
        c=validate_config(dict(opponents=[d['opponent']],policies=['Attack','Adaptive'],games=n,
                               budget=128,seed=d['seed'],service='Alternate'))
        rows=[];start=time.monotonic()
        try:run_experiment(e,c,rows.append,lambda:time.monotonic()-start>BATCH_SECONDS)
        except Cancelled:return jsonify(error='超过云端计算时限，未生成完整结果；请减少局数'),503
        return jsonify(schema='shuttlelab-online-mini-v1',kernel_sha256=e.digest,status='completed',
                       config=c,summary=summarize(rows,c),games=rows,elapsed_seconds=time.monotonic()-start,
                       note='小样本体验，已知对手风格；非统计显著性或实战效果证据。')

    @app.get('/research')
    @app.get('/advisor')
    def research():return page('research.html',s=sensitivity['summary'],ref=reference['summary'],cfg=reference['config'])

    @app.get('/api/online/reference/<name>')
    def reference_download(name):
        if name=='comparison':return attach(reference,'ShuttleLab_reference_comparison.json')
        if name=='sensitivity':return attach(sensitivity,'ShuttleLab_reference_sensitivity.json')
        abort(404)

    @app.get('/report/experiment/reference')
    def report():
        a=recommend(reference);a.update(kernel=e.digest,summary=reference['summary'])
        portable='download' in request.args
        body=research_page('batch',a=a,sid='reference',portable=portable)
        return html_download(body,'ShuttleLab_reference_report') if portable else body

    @app.get('/validation')
    def validation_page():return page('validation.html',v=validation,states=e.ns,budgets=CLOUD_BUDGETS,capacity=capacity,max_shots=max_shots,ttl=ttl//60)

    return app

app=create_app()
if __name__=='__main__':
    # Development/Windows preview only. Gunicorn is used in the cloud.
    port=int(os.environ.get('PORT','8000'))
    if os.environ.get('ONLINE_OPEN_BROWSER')=='1':
        import threading, webbrowser
        timer=threading.Timer(2.0,lambda:webbrowser.open(f'http://127.0.0.1:{port}/home'))
        timer.daemon=True
        timer.start()
    app.run(host='127.0.0.1',port=port,debug=False,threaded=True,use_reloader=False)
