"""Threaded sensitivity manager, independent from stage 4AB results."""
from dataclasses import dataclass,field
from pathlib import Path
from threading import Thread,Event,RLock
from collections import OrderedDict
from typing import Optional
import time,json,uuid
from lab_engine import Cancelled
from advisor_engine import OUT,SCHEMA,sensitivity_config,total_units,run_sensitivity,sens_summary,write_sensitivity,cond_key

@dataclass
class Task:
    id:str
    config:dict
    rows:list=field(default_factory=list)
    status:str='queued'
    started:float=field(default_factory=time.monotonic)
    elapsed:Optional[float]=None
    error:Optional[str]=None
    cancel:Event=field(default_factory=Event)
    cache:Optional[tuple]=None
    current:str=''

class SensitivityManager:
    def __init__(self,e,out=OUT/'jobs',reference=OUT/'sensitivity_reference.json'):
        self.e=e;self.out=Path(out);self.reference=Path(reference);self.lock=RLock();self.tasks=OrderedDict();self.active=None
    def start(self,raw):
        c=sensitivity_config(raw)
        with self.lock:
            if self.active:raise RuntimeError('已有敏感性实验正在运行')
            j=Task(uuid.uuid4().hex,c);self.tasks[j.id]=j;self.active=j.id
            while len(self.tasks)>6:self.tasks.popitem(last=False)
            Thread(target=self._work,args=(j,),name='shuttlelab-sensitivity',daemon=True).start()
            return j.id
    def _work(self,j):
        with self.lock:
            if not j.cancel.is_set():j.status='running'
        def add(r):
            with self.lock:
                j.rows.append(r)
                j.current=f"planning|{r['budget']}|{r['repeat']}" if r['kind']=='planning' else cond_key(r)
        status='completed';error=None
        try:run_sensitivity(self.e,j.config,add,j.cancel.is_set)
        except Cancelled:status='cancelled'
        except Exception as exc:status='failed';error=f'{type(exc).__name__}: {exc}'
        elapsed=time.monotonic()-j.started
        try:write_sensitivity(self.out/(j.id+'.json'),self.e,j.config,j.rows,elapsed,status)
        except Exception as exc:status='failed';error=f'保存失败: {exc}'
        with self.lock:
            j.status=status;j.elapsed=elapsed;j.error=error
            if self.active==j.id:self.active=None
    def _read(self,jid):
        if jid=='reference':p=self.reference
        elif len(jid)==32 and all(ch in '0123456789abcdef' for ch in jid):p=self.out/(jid+'.json')
        else:raise KeyError(jid)
        if not p.is_file():raise KeyError(jid)
        obj=json.loads(p.read_text(encoding='utf-8'))
        if obj.get('schema')!=SCHEMA or obj.get('kernel_sha256')!=self.e.digest:raise ValueError('敏感性数据与当前模型不一致')
        return obj
    def state(self):
        with self.lock:
            latest=next(reversed(self.tasks),None)
            if latest is None and self.out.is_dir():
                for p in sorted(self.out.glob('*.json'),key=lambda p:p.stat().st_mtime,reverse=True):
                    try:self._read(p.stem)
                    except (KeyError,ValueError,OSError):continue
                    latest=p.stem;break
            return dict(active=self.active,latest=latest,reference=self.reference.is_file())
    def stop(self,jid):
        with self.lock:
            j=self.tasks[jid]
            if j.status in ('queued','running','cancelling'):
                j.cancel.set();j.status='cancelling'
    def snapshot(self,jid,full=False):
        with self.lock:
            j=self.tasks.get(jid)
            if j is None:
                x=self._read(jid)
                result=dict(id=jid,source='reference' if jid=='reference' else 'job',status=x['status'],config=x['config'],
                   done=len(x['rows']),total=total_units(x['config']),elapsed_seconds=x['elapsed_seconds'],eta_seconds=None,
                   current='',error=None,kernel_sha256=self.e.digest,summary=x['summary'])
                if full:result['rows']=x['rows']
                return result
            rows=list(j.rows);n=len(rows);cache=j.cache
            elapsed=j.elapsed if j.elapsed is not None else time.monotonic()-j.started
            result=dict(id=jid,source='job',status=j.status,config=j.config.copy(),done=n,total=total_units(j.config),
                elapsed_seconds=elapsed,eta_seconds=max(0.,elapsed*(total_units(j.config)-n)/n) if n and j.status=='running' else None,
                current=j.current,error=j.error,kernel_sha256=self.e.digest)
        if cache and cache[0]==n:summary=cache[1]
        else:
            summary=sens_summary(rows,result['config'])
            with self.lock:j.cache=(n,summary)
        result['summary']=summary
        if full:result['rows']=rows
        return result
