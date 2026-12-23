"""Connect 4C extension to the existing local Flask app, no external assets."""
from pathlib import Path
import csv,io,json
from flask import request,jsonify,send_file,Response
from advisor_engine import OUT,SCHEMA,SENS_DEFAULT,LEVELS,conditions,BUDGETS,list_states,explain,recommend
from advisor_jobs import SensitivityManager
from live_engine import LiveMatch
from deployment import deployment_from
SRC=Path(__file__).resolve().parent/'advisor_src'

def setup(app,e,lab_mgr,ref,start_lock,sens_dir=None,sens_reference=None):
    sm=SensitivityManager(e,sens_dir if sens_dir is not None else OUT/'jobs',
                         sens_reference if sens_reference is not None else OUT/'sensitivity_reference.json')
    app.extensions['advisor_sensitivity']=sm
    @app.get('/advisor')
    def advisor():return send_file(SRC/'index.html',mimetype='text/html')
    @app.get('/advisor/style.css')
    def advisor_css():return send_file(SRC/'style.css',mimetype='text/css')
    @app.get('/advisor/app.js')
    def advisor_js():return send_file(SRC/'app.js',mimetype='application/javascript')
    @app.get('/api/advisor/config')
    def advisor_config():
        lab=lab_mgr.list_state()
        return jsonify(states=list_states(e),sensitivity_default=SENS_DEFAULT,levels=LEVELS,budgets=BUDGETS,
             conditions=conditions(),sensitivity=sm.state(),lab=lab,kernel_sha256=e.digest,model_states=e.ns)
    @app.get('/api/advisor/recommendation/<sid>')
    def advisor_recommendation(sid):
        try:raw=ref() if sid=='reference' else lab_mgr.result(sid)
        except (KeyError,FileNotFoundError):return jsonify(error='对照实验不存在'),404
        result=recommend(raw)
        # Only completed valid rows are eligible for exact sample replay.
        for r in result['result']:
            r['replay_games']=[{k:g[k] for k in ('policy','seed','initial_server','p1','p2')} for g in raw['games']
                if raw['status']=='completed' and g['opponent']==r['opponent'] and g['valid']]
        return jsonify(source=sid,kernel_sha256=e.digest,**result)
    @app.post('/api/advisor/deploy')
    def advisor_deploy():
        d=request.get_json(silent=True)
        if not isinstance(d,dict) or not isinstance(d.get('source'),str):raise ValueError('缺少实验来源')
        source=d['source']
        try:raw=ref() if source=='reference' else lab_mgr.result(source)
        except (KeyError,FileNotFoundError):return jsonify(error='对照实验不存在'),404
        config,proof=deployment_from(e,raw,source,d)
        m=LiveMatch(e,proof['seed'],config,proof['initial_server'],proof)
        sid=app.extensions['register_live_match'](m)
        return jsonify(session=sid,url='/?session='+sid,deployment=proof),201
    @app.post('/api/advisor/explain')
    def advisor_explain():
        d=request.get_json(silent=True)
        if not isinstance(d,dict) or set(d)-{'state','opponent','strength','budget','seed','branch'} or 'state' not in d:
            raise ValueError('请选择状态和模型参数')
        return jsonify(explain(e,d['state'],d.get('opponent','Attack'),d.get('strength',1.),d.get('budget',512),d.get('seed',2026),d.get('branch')))
    @app.post('/api/advisor/sensitivity')
    def advisor_start():
        d=request.get_json(silent=True)
        if not isinstance(d,dict):raise ValueError('缺少敏感性实验配置')
        with start_lock:
            if lab_mgr.list_state()['active']:return jsonify(error='4AB 对照实验正在运行，请先等待完成或停止'),409
            try:return jsonify(id=sm.start(d)),202
            except RuntimeError as exc:return jsonify(error=str(exc),**sm.state()),409
    @app.get('/api/advisor/sensitivity/<sid>')
    def advisor_status(sid):
        try:return jsonify(sm.snapshot(sid))
        except KeyError:return jsonify(error='敏感性实验不存在'),404
    @app.post('/api/advisor/sensitivity/<sid>/cancel')
    def advisor_cancel(sid):
        try:sm.stop(sid);return jsonify(sm.snapshot(sid))
        except KeyError:return jsonify(error='敏感性实验不存在'),404
    @app.get('/api/advisor/sensitivity/<sid>/export/<fmt>')
    def advisor_export(sid,fmt):
        try:d=sm.snapshot(sid,full=True)
        except KeyError:return jsonify(error='敏感性实验不存在'),404
        if fmt=='json':
            body=json.dumps(d,ensure_ascii=False,indent=2,allow_nan=False);mime='application/json'
        elif fmt=='csv':
            fields=['kind','opponent','policy','strength','budget','seed','repeat','valid','p1','p2','p1_win','rallies','strokes',
                    'searches','rollouts','capped_rollouts','search_ms','wall_ms','mae','regret','seconds','states','capped']
            b=io.StringIO();w=csv.DictWriter(b,fieldnames=fields,extrasaction='ignore');w.writeheader();w.writerows(d['rows'])
            body='\ufeff'+b.getvalue();mime='text/csv; charset=utf-8'
        else:raise ValueError('unsupported format')
        return Response(body,mimetype=mime,headers={'Content-Disposition':f'attachment; filename=ShuttleLab_sensitivity_{sid[:12]}.{fmt}'})
    return sm
