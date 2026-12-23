from pathlib import Path
from collections import Counter
import hashlib,json
ROOT=Path(__file__).resolve().parent
def build():
    arena=ROOT/'arena_src'
    live=ROOT/'live_src'
    decision=ROOT/'results_v2_decision'
    kernel=ROOT/'results_v2_stage2'/'simulation_kernel.json'
    games=[json.loads((decision/f'game_trace_{name}.json').read_text(encoding='utf-8')) for name in ('balanced','attack','control')]
    T=json.loads(kernel.read_text(encoding='utf-8'))
    digest=hashlib.sha256(kernel.read_bytes()).hexdigest()
    assert all(g['kernel_sha256']==digest for g in games), 'History traces and live kernel must match'
    zones={k:[Counter(x['zone'] for x in pool)[i] for i in range(1,10)] for k,pool in T['pools'].items()}
    assert all(sum(v)>0 for v in zones.values())
    s=(live/'template.html').read_text(encoding='utf-8')
    s=s.replace('/*DATA*/',json.dumps({'games':games,'zones':zones,'kernel_sha256':digest},ensure_ascii=False,separators=(',',':')).replace('<','\\u003c'))
    for path in [arena/'three.min.js',arena/'arena.js',live/'adjudication.js',live/'replay.js']:
        js=path.read_text(encoding='utf-8')
        assert '</script' not in js.lower()
        s=s.replace('/*'+path.name+'*/',js)
    s=s.replace('/*LICENSE*/',(arena/'THREE_LICENSE.txt').read_text(encoding='utf-8'))
    (ROOT/'live.html').write_text(s,encoding='utf-8')
if __name__=='__main__':build()
