"""4A/4B local Flask laboratory. Existing / live simulation is preserved."""
from pathlib import Path
from threading import Timer, RLock
import argparse, csv, io, json, webbrowser
from flask import jsonify, request, send_file, Response
from werkzeug.serving import make_server
from decision_engine import Engine, STYLES, POLICIES
from live_engine import BUDGETS
from live_server import create_app as live_app
from lab_engine import DEFAULT, OUT, SCHEMA
from lab_jobs import JobManager
ROOT=Path(__file__).resolve().parent
SRC=ROOT/'lab_src'

def create_app(engine=None,job_dir=None,reference=None,sens_dir=None,sens_reference=None,archive_dir=None):
    e=engine or Engine()
    app=live_app(e,archive_dir)
    mgr=JobManager(e,job_dir if job_dir is not None else OUT/'jobs')
    reference=Path(reference if reference is not None else OUT/'reference.json')
    app.extensions['lab_jobs']=mgr
    def ref():
        if not reference.is_file():raise FileNotFoundError
        x=json.loads(reference.read_text(encoding='utf-8'))
        if x.get('kernel_sha256')!=e.digest or x.get('schema')!=SCHEMA:raise ValueError('参考实验与当前模型不一致，请运行新实验')
        return x
    from advisor_routes import setup
    start_lock=RLock()
    sm=setup(app,e,mgr,ref,start_lock,sens_dir,sens_reference)
    @app.get('/lab')
    def page():return send_file(SRC/'index.html',mimetype='text/html')
    @app.get('/lab/style.css')
    def css():return send_file(SRC/'style.css',mimetype='text/css')
    @app.get('/lab/app.js')
    def js():return send_file(SRC/'app.js',mimetype='application/javascript')
    @app.get('/api/lab/config')
    def config():return jsonify(default=DEFAULT,opponents=STYLES,policies=POLICIES,budgets=BUDGETS,kernel_sha256=e.digest,
        model_states=e.ns,anchor='Attack',mix=e.mix,**mgr.list_state())
    @app.get('/api/lab/reference')
    def reference_result():
        try:x=ref()
        except FileNotFoundError:return jsonify(error='暂无参考实验，请启动新的实验'),404
        c=x['config'];n=x['summary']['attempted']
        return jsonify(id='reference',source='reference',status=x['status'],config=c,summary=x['summary'],done=n,
                       total=c['games']*len(c['opponents'])*len(c['policies']),elapsed_seconds=x['elapsed_seconds'],
                       eta_seconds=None,kernel_sha256=e.digest,current='',error=None)
    @app.post('/api/lab/jobs')
    def start():
        d=request.get_json(silent=True)
        if not isinstance(d,dict):return jsonify(error='缺少实验配置'),400
        with start_lock:
            if sm.state()['active']:return jsonify(error='4C 敏感性实验正在运行，请等待完成或停止'),409
            try:return jsonify(id=mgr.start(d)),202
            except RuntimeError as exc:return jsonify(error=str(exc),**mgr.list_state()),409
    @app.get('/api/lab/jobs')
    def jobs():return jsonify(**mgr.list_state())
    @app.get('/api/lab/jobs/<jid>')
    def status(jid):
        try:return jsonify(mgr.snapshot(jid))
        except KeyError:return jsonify(error='实验不存在，可能已关闭服务器'),404
    @app.post('/api/lab/jobs/<jid>/cancel')
    def cancel(jid):
        try:mgr.stop(jid);return jsonify(mgr.snapshot(jid))
        except KeyError:return jsonify(error='实验不存在'),404
    @app.get('/api/lab/export/<jid>/<fmt>')
    def lab_export(jid,fmt):
        try:data=ref() if jid=='reference' else mgr.result(jid)
        except (KeyError,FileNotFoundError):return jsonify(error='实验不存在'),404
        if fmt=='json':
            body=json.dumps(data,ensure_ascii=False,allow_nan=False,indent=2);mime='application/json'
        elif fmt=='csv':
            buf=io.StringIO();cols=['opponent','policy','seed','initial_server','valid','reason','p1','p2','p1_win','rallies','strokes','searches','rollouts','capped_rollouts','search_ms','wall_ms']
            w=csv.DictWriter(buf,fieldnames=cols,extrasaction='ignore');w.writeheader();w.writerows(data['games'])
            body='\ufeff'+buf.getvalue();mime='text/csv; charset=utf-8'
        else:return jsonify(error='unsupported format'),400
        return Response(body,mimetype=mime,headers={'Content-Disposition':f'attachment; filename=ShuttleLab_lab_{jid[:12]}.{fmt}'})
    from platform_routes import setup as setup_platform, LIMIT
    app.config['MAX_CONTENT_LENGTH']=LIMIT
    setup_platform(app,e,app.extensions['archive_dir'],mgr,ref)
    return app

def main():
    p=argparse.ArgumentParser();p.add_argument('--port',type=int,default=8765);p.add_argument('--no-browser',action='store_true')
    a=p.parse_args()
    from build_live import build
    build()
    app=create_app()
    server=make_server('127.0.0.1',a.port,app,threaded=True)
    url=f'http://127.0.0.1:{a.port}/home'
    print(f'\nShuttleLab V2 | Final Real-time Tactical Platform\n{url}\nBatch laboratory: http://127.0.0.1:{a.port}/lab\n3D live simulation: http://127.0.0.1:{a.port}/\nKeep this terminal open. Ctrl+C to stop.\n',flush=True)
    if not a.no_browser:Timer(.8,lambda:webbrowser.open(url)).start()
    try:server.serve_forever()
    except KeyboardInterrupt:pass
    finally:server.server_close()
if __name__=='__main__':main()
