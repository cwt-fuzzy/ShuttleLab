from pathlib import Path
import json,collections
root=Path(__file__).resolve().parent
src=root/'arena_src'
d=root/'results_v2_decision'
load=lambda name:json.loads((d/name).read_text(encoding='utf-8'))
policy=load('decision_policy.json')
games=[load('game_trace_'+opp+'.json') for opp in ('balanced','attack','control')]
assert all(g['kernel_sha256']==policy['kernel_sha256'] for g in games)
pools={}
for k,v in policy['pools'].items():
 counts=collections.Counter(x['zone'] for x in v)
 pools[k]=[counts[i] for i in range(1,10)]
data={'games':games,'zones':pools}
s=(src/'arena_template.html').read_text(encoding='utf-8')
for name in ['three.min.js','arena.js','replay.js']:
 code=(src/name).read_text(encoding='utf-8')
 assert '</script' not in code.lower()
 s=s.replace('/*'+name+'*/',code)
s=s.replace('/*DATA*/',json.dumps(data,ensure_ascii=False,separators=(',',':')).replace('<','\\u003c'))
s=s.replace('/*LICENSE*/',(src/'THREE_LICENSE.txt').read_text(encoding='utf-8'))
(root/'ShuttleLab_V2_三维战术回放_转播优化版.html').write_text(s,encoding='utf-8')
