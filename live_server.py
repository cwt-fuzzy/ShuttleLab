"""Local-only Flask server. No cloud services or external web assets required."""
from pathlib import Path
from collections import OrderedDict
from threading import RLock, Timer
import webbrowser
import argparse
import uuid
import json
from flask import Flask, request, jsonify, send_file, Response
from werkzeug.serving import make_server
from decision_engine import Engine
from live_engine import LiveMatch
ROOT=Path(__file__).resolve().parent
PAGE=ROOT/'live.html'
def create_app(engine=None,archive_dir=None):
    e = engine or Engine()
    app = Flask(__name__, static_folder=None)
    app.config['MAX_CONTENT_LENGTH']=16*1024
    app.json.sort_keys=False
    sessions=OrderedDict()
    lock=RLock()
    archive_dir=Path(archive_dir) if archive_dir is not None else ROOT/'results_v2_live'/'deployed'
    app.extensions['archive_dir']=archive_dir
    def register(m):
        sid=uuid.uuid4().hex
        with lock:
            sessions[sid]=m
            if len(sessions)>24:sessions.popitem(last=False)
        return sid
    app.extensions['register_live_match']=register
    def archive(m,sid):
        if not m.game_over or m.invalid_reason or m.archive:return
        name=sid+'.json'
        try:
            archive_dir.mkdir(parents=True,exist_ok=True)
            path=archive_dir/name
            tmp=path.with_suffix('.tmp')
            m.archive=name
            tmp.write_text(json.dumps(m.export(),ensure_ascii=False,indent=2,allow_nan=False),encoding='utf-8')
            tmp.replace(path)
        except (OSError,ValueError) as exc:
            m.archive=None
            m.archive_error='自动保存失败，请手动导出：'+str(exc)
    def payload():
        data=request.get_json(silent=True)
        if not isinstance(data,dict):raise ValueError('expected JSON object')
        return data
    def reply(m, sid):
        return jsonify(session=sid, **m.snapshot())
    @app.after_request
    def local_headers(response):
        response.headers['Cache-Control']='no-store'
        response.headers['X-Content-Type-Options']='nosniff'
        return response
    @app.errorhandler(ValueError)
    def invalid(exc):
        return jsonify(error=str(exc)),400
    @app.get('/')
    def home():
        return send_file(PAGE, mimetype='text/html')
    @app.get('/api/health')
    def health():
        return jsonify(status='ok', kernel_sha256=e.digest, model_states=e.ns, mode='live')
    @app.post('/api/match')
    def create():
        d=payload()
        m=LiveMatch(e,d.get('seed',2026),d.get('config',{}),initial_server=d.get('initial_server',1),opponent_model=d.get('opponent_model','known'))
        return reply(m,register(m))
    @app.route('/api/match/<sid>',methods=['GET','POST'])
    def match(sid):
        with lock:
            m=sessions.get(sid)
            if m is None:return jsonify(error='session missing; create a match'),404
            sessions.move_to_end(sid)
            if request.method=='GET':return reply(m,sid)
            d=payload()
            if type(d.get('revision')) is not int or d['revision']!=m.revision:
                return jsonify(error='stale revision; refresh state before retry',session=sid,**m.snapshot()),409
            action=d.get('action')
            if action=='step':m.advance(d.get('config',{}))
            elif action=='next':m.next_rally()
            elif action=='finish':
                # Same transition and RNG sequence as play. Skip only rendering and intermediate responses.
                while not m.game_over:
                    if m.pending is None:m.next_rally()
                    m.advance(d.get('config',{}))
            else:raise ValueError('invalid action')
            archive(m,sid)
            return reply(m,sid)
    @app.get('/api/match/<sid>/export')
    def export(sid):
        with lock:
            if sid in sessions:data=sessions[sid].export()
            elif len(sid)==32 and all(ch in '0123456789abcdef' for ch in sid) and (archive_dir/(sid+'.json')).is_file():
                data=json.loads((archive_dir/(sid+'.json')).read_text(encoding='utf-8'))
            else:return jsonify(error='session missing'),404
        return Response(json.dumps(data,ensure_ascii=False,indent=2,allow_nan=False),mimetype='application/json',
                        headers={'Content-Disposition':'attachment; filename=ShuttleLab_live_trace.json'})
    return app
def main():
    p=argparse.ArgumentParser()
    p.add_argument('--port',type=int,default=8765)
    p.add_argument('--no-browser',action='store_true')
    args=p.parse_args()
    # Rebuild from the exact local kernel and retained traces before serving.
    from build_live import build
    build()
    from lab_server import create_app as platform
    app=platform()
    url=f'http://127.0.0.1:{args.port}/'
    server=make_server('127.0.0.1',args.port,app,threaded=True)
    print(f'\nShuttleLab V2 | Live simulation - {url}\nKeep this terminal open. Ctrl+C to stop.\n',flush=True)
    if not args.no_browser:Timer(1.3,lambda:webbrowser.open(url)).start()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
if __name__=='__main__':main()
