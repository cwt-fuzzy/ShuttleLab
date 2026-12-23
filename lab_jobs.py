"""Threaded local experiment runner with progress, cancellation and atomic results."""
from dataclasses import dataclass, field
from pathlib import Path
from threading import Thread, Event, RLock
from collections import OrderedDict
from typing import Optional
import time, json, uuid
from lab_engine import OUT, SCHEMA, summarize, validate_config, run_experiment, export_result, Cancelled

@dataclass
class Job:
    id: str
    config: dict
    rows: list=field(default_factory=list)
    status: str='queued'
    error: Optional[str]=None
    started: float=field(default_factory=time.monotonic)
    elapsed: Optional[float]=None
    cancel: Event=field(default_factory=Event)
    thread: Optional[Thread]=None
    summary_cache: Optional[tuple]=None
    current: str=''
    @property
    def total(self):return self.config['games']*len(self.config['opponents'])*len(self.config['policies'])

class JobManager:
    def __init__(self,engine,out=OUT/'jobs'):
        self.e=engine;self.out=Path(out);self.lock=RLock();self.jobs=OrderedDict();self.active=None
    def start(self,config):
        c=validate_config(config)
        with self.lock:
            if self.active is not None:raise RuntimeError('已有实验正在运行，请等待完成或点击停止')
            j=Job(uuid.uuid4().hex,c)
            self.jobs[j.id]=j
            self.active=j.id
            while len(self.jobs)>8:self.jobs.popitem(last=False)
            j.thread=Thread(target=self._work,args=(j,),name='shuttlelab-batch',daemon=True);j.thread.start()
            return j.id
    def _work(self,j):
        with self.lock:j.status='running'
        def add(row):
            with self.lock:
                j.rows.append(row);j.current=row['opponent']+'|'+row['policy']
        status='completed';error=None
        try:run_experiment(self.e,j.config,add,j.cancel.is_set)
        except Cancelled:status='cancelled'
        except Exception as exc:status='failed';error=f'{type(exc).__name__}: {exc}'
        elapsed=time.monotonic()-j.started
        try:export_result(self.out/(j.id+'.json'),self.e,j.config,j.rows,elapsed,status)
        except Exception as exc:status='failed';error=f'结果保存失败: {exc}'
        with self.lock:
            j.status=status;j.error=error;j.elapsed=elapsed
            if self.active==j.id:self.active=None
    def stop(self,jid):
        with self.lock:
            j=self.jobs[jid]
            if j.status in ('running','queued'):
                j.cancel.set();j.status='cancelling'
    def _saved(self,jid):
        if len(jid)!=32 or any(ch not in '0123456789abcdef' for ch in jid):raise KeyError(jid)
        path=self.out/(jid+'.json')
        if not path.is_file():raise KeyError(jid)
        x=json.loads(path.read_text(encoding='utf-8'))
        if x.get('kernel_sha256')!=self.e.digest or x.get('schema')!=SCHEMA:raise KeyError(jid)
        return x
    def list_state(self):
        with self.lock:
            latest=next(reversed(self.jobs),None)
            if latest is None and self.out.is_dir():
                for path in sorted(self.out.glob('*.json'),key=lambda p:p.stat().st_mtime,reverse=True):
                    try:self._saved(path.stem)
                    except (KeyError,ValueError,OSError):continue
                    latest=path.stem;break
            return dict(active=self.active,latest=latest)
    def snapshot(self,jid):
        with self.lock:
            if jid not in self.jobs:
                x=self._saved(jid);c=x['config'];n=x['summary']['attempted']
                return dict(id=jid,source='job',status=x['status'],config=c,total=c['games']*len(c['opponents'])*len(c['policies']),
                            done=n,elapsed_seconds=x['elapsed_seconds'],error=None,current='',kernel_sha256=self.e.digest,
                            eta_seconds=None,summary=x['summary'])
            j=self.jobs[jid];rows=list(j.rows);n=len(rows);cache=j.summary_cache
            elapsed=j.elapsed if j.elapsed is not None else time.monotonic()-j.started
            meta=dict(id=j.id,source='job',status=j.status,config=j.config.copy(),total=j.total,done=n,
                 elapsed_seconds=elapsed,error=j.error,current=j.current,kernel_sha256=self.e.digest,
                 eta_seconds=max(0.,elapsed*(j.total-n)/n) if n and j.status=='running' else None)
        if cache and cache[0]==n:summary=cache[1]
        else:
            summary=summarize(rows,meta['config'])
            with self.lock:j.summary_cache=(n,summary)
        return {**meta,'summary':summary}
    def result(self,jid):
        with self.lock:
            if jid not in self.jobs:return self._saved(jid)
            j=self.jobs[jid];rows=list(j.rows);c=j.config.copy();status=j.status
            elapsed=j.elapsed if j.elapsed is not None else time.monotonic()-j.started
        return dict(schema=SCHEMA,kernel_sha256=self.e.digest,config=c,status=status,
                    elapsed_seconds=elapsed,summary=summarize(rows,c),games=rows)
