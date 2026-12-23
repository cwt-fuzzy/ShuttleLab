"""Offline post-match workspace and portable reports."""
from pathlib import Path
import json, re, hashlib
from flask import request, jsonify, send_file, render_template_string, Response
from advisor_engine import recommend
from postmatch import analyse

ROOT=Path(__file__).resolve().parent
SRC=ROOT/'platform_src'
EXAMPLE=ROOT/'results_v2_integrated'/'example_deployed_trace.json'
FINAL=ROOT/'results_v2_final'
EXAMPLES={'example':EXAMPLE,'online-example':FINAL/'online_example.json','switch-example':FINAL/'switch_example.json'}
LIMIT=32*1024*1024

def setup(app,e,archive,lab,ref):
    folder=Path(archive)
    def valid(s):return isinstance(s,str) and re.fullmatch('[a-f0-9]{32}',s)
    def filepath(s):
        if s in EXAMPLES:return EXAMPLES[s]
        if not valid(s):raise ValueError('无效的比赛编号')
        return folder/(s+'.json')
    def read(s):
        p=filepath(s)
        if not p.is_file() or p.stat().st_size>LIMIT:raise ValueError('找不到比赛，或记录超过32 MB')
        return p.read_bytes()
    def decode(raw):
        try:
            t=json.loads(raw.decode('utf-8-sig'),parse_constant=lambda _:None)
            a=analyse(e,t)
            return t,a
        except (KeyError,TypeError,AttributeError,IndexError,ArithmeticError,RecursionError,json.JSONDecodeError,UnicodeError):
            raise ValueError('记录损坏或缺少逐拍证据。请使用三维比赛导出的完整 JSON。') from None
    def catalog():
        items=[];skipped=0
        for p in sorted(folder.glob('*.json'),key=lambda x:x.stat().st_mtime,reverse=True)+[p for p in EXAMPLES.values() if p.is_file()]:
            sid=next((k for k,v in EXAMPLES.items() if v==p),p.stem)
            try:
                t=json.loads(read(sid).decode('utf-8-sig'))
                if t['kernel_sha256']!=e.digest or not t.get('score_final') or t.get('invalid_reason'):raise ValueError()
                items.append(dict(id=sid,score=t['score_final'],seed=t['seed'],shots=t['total_shots'],searches=t['searches'],
                                config=t['config'],mode=(t.get('deployment') or {}).get('mode','free')))
            except (KeyError,ValueError,TypeError,OSError,AttributeError,RecursionError):skipped+=1
        return items,skipped
    def page(template,**ctx):
        return render_template_string((SRC/(template+'.html')).read_text(encoding='utf8'),
             css=(SRC/'platform.css').read_text(encoding='utf8'),js=(SRC/(template+'.js')).read_text(encoding='utf8'),
             nav=(SRC/'nav.html').read_text(encoding='utf8'),**ctx)
    def download(body,name):
        return Response(body,mimetype='text/html',headers={'Content-Disposition':'attachment; filename='+name+'.html'})
    @app.get('/home')
    def home4e():
        items,skipped=catalog()
        return page('home',items=items,skipped=skipped,states=e.ns,latest=lab.list_state()['latest'])
    @app.get('/validation')
    def validation4e():
        a=json.loads((FINAL/'validation.json').read_text(encoding='utf8'))
        ui=json.loads((FINAL/'ui_checks.json').read_text(encoding='utf8')) if (FINAL/'ui_checks.json').exists() else {}
        browser=json.loads((FINAL/'browser_checks.json').read_text(encoding='utf8')) if (FINAL/'browser_checks.json').exists() else {}
        demo=decode(read('switch-example'))[1]
        curve=demo['belief_curve'];change=next(i for i,b in enumerate(curve) if i and b['actual_style']!=curve[i-1]['actual_style'])
        switch=dict(seed=demo['seed'],score=demo['score'],n=demo['observations'],before=curve[change-1],after=curve[-1],index=change+1)
        body=page('validation',a=a,ui=ui,browser=browser,switch=switch,portable='download' in request.args)
        return download(body,'ShuttleLab_system_validation') if 'download' in request.args else body
    @app.get('/api/validation/results')
    def raw_validation():
        return send_file(FINAL/'validation.json',as_attachment=True)
    @app.get('/scene/<asset>')
    def asset4e(asset):
        if asset not in ('arena.js','three.min.js'):raise ValueError('无此资源')
        return send_file(ROOT/'arena_src'/asset)
    @app.post('/api/review/import')
    def import4e():
        if request.mimetype!='application/json' or not request.content_length or request.content_length>LIMIT:
            raise ValueError('请选择32 MB以内的三维比赛 JSON')
        raw=request.get_data()
        decode(raw)
        sid=hashlib.sha256(raw).hexdigest()[:32]
        folder.mkdir(exist_ok=True,parents=True)
        dest=filepath(sid)
        if not dest.exists():
            try:
                with dest.open('xb') as f:f.write(raw)
            except FileExistsError:pass
        return jsonify(id=sid)
    @app.get('/api/review/<sid>')
    def api4e(sid):return jsonify(decode(read(sid))[1])
    @app.get('/review')
    @app.get('/review/<sid>')
    def review4e(sid=None):
        if sid is None:sid=catalog()[0][0]['id']
        data=decode(read(sid))[1]
        portable='download' in request.args
        body=page('review',a=data,sid=sid,portable=portable)
        return download(body,'ShuttleLab_game_'+sid) if portable else body
    @app.get('/api/review/<sid>/trace')
    def trace4e(sid):
        return Response(read(sid),mimetype='application/json',headers={'Content-Disposition':'attachment; filename=game_'+sid+'.json'})
    @app.get('/api/review/<sid>/animation')
    def play4e(sid):
        # Only send whitelisted, checked data to the WebGL player.
        a=decode(read(sid))[1];rs=[]
        for r in a['rows']:
            seq=[]
            for x in r['shots']:
                s=dict(stroke=x['j'],hitter=x['h'],type=x['k'],sampled_metadata=dict(zone=x['zone']))
                if 'point_award' in x:s['point_award']=x['point_award']
                if 'probs' in x:
                    s['executed_next_distribution']=dict(zip(a['labels'],x.get('executed_probs',x['probs'])))
                    if x['h']==1:s['opponent_prediction']=dict(zip(a['labels'],x['probs']))
                    elif 'decision' in x:
                        d=x['decision']
                        s['decision']=dict(selected_strategy=d['pick'],candidate_win_probability=dict(zip(a['candidates'],d['mc'])))
                    else:s['fixed_policy']=x['policy']
                seq.append(s)
            # Keep original service zone for deterministic visual geometry.
            rs.append(dict(strokes=seq,server=r['server'],score_before=r['before'],score_after=r['score'],winner=r['winner'],point_award=seq[-1]['point_award']))
        return jsonify(rallies=rs)
    @app.get('/report/experiment/<sid>')
    def batch4e(sid):
        try:raw=ref() if sid=='reference' else lab.result(sid)
        except (KeyError,FileNotFoundError):raise ValueError('找不到对照实验')
        if raw['status']!='completed':raise ValueError('请等待实验完整结束后生成报告')
        view=recommend(raw)
        view.update(kernel=e.digest,summary=raw['summary'])
        body=page('batch',a=view,sid=sid,portable='download' in request.args)
        return download(body,'ShuttleLab_experiment_'+sid) if 'download' in request.args else body
