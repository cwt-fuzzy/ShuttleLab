"""Production Gunicorn smoke check: actual TCP/HTTP requests, not Flask test client."""
import os,sys,subprocess,time,json,urllib.request,urllib.error,http.cookiejar,socket
from pathlib import Path
def main():
    with socket.socket() as s:
        s.bind(('127.0.0.1',0));port=s.getsockname()[1]
    base='http://127.0.0.1:'+str(port)
    env=dict(os.environ,PORT=str(port),ONLINE_HTTPS='0',OPENBLAS_NUM_THREADS='1',OMP_NUM_THREADS='1')
    proc=subprocess.Popen([sys.executable,'-m','gunicorn','-c','gunicorn_online.py','online_server:app'],env=env,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
    def client():return urllib.request.build_opener(urllib.request.ProxyHandler({}),urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
    def req(c,path,data=None):
        r=urllib.request.Request(base+path, data=None if data is None else json.dumps(data).encode(),headers={} if data is None else {'Content-Type':'application/json','Origin':base})
        try:
            with c.open(r,timeout=20) as x:return x.status,x.read(),dict(x.headers)
        except urllib.error.HTTPError as e:return e.code,e.read(),dict(e.headers)
    try:
        c,b=client(),client()
        for _ in range(100):
            try:
                if req(c,'/api/health')[0]==200:break
            except OSError:time.sleep(.1)
        else:raise RuntimeError('Gunicorn unavailable')
        for path in ['/home','/','/online-assets/replay.js','/online-assets/three.min.js','/api/health','/lab','/research']:
            assert req(c,path)[0]==200,path
        code,body,h=req(c,'/api/match',{'seed':2026,'config':{'budget':128}})
        assert code==201;state=json.loads(body);path='/api/match/'+state['session']
        assert req(b,path)[0]==404 and req(b,path+'/export')[0]==404
        code,body,_=req(c,path,{'revision':state['revision'],'action':'step'})
        assert code==200 and json.loads(body)['revision']==1
        assert req(c,path,{'revision':0,'action':'step'})[0]==409
        assert req(c,'/api/online/experiment',{'opponent':'Control','games':1,'seed':2026})[0]==200
        print(json.dumps({'status':'PASS','server':'Gunicorn 23 / one gthread worker / TCP loopback','http_routes':7,'create_step_stale_isolation':True,'mini_batch':True},indent=2))
    finally:
        proc.terminate()
        try:proc.wait(timeout=8)
        except subprocess.TimeoutExpired:proc.kill()
if __name__=='__main__':main()
