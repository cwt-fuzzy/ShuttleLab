"""4D: verified laboratory-to-live handoff. No planning is performed here."""
from advisor_engine import recommend
from copy import deepcopy

def deployment_from(e,raw,source,d):
    if not isinstance(d,dict) or set(d)-{'source','opponent','policy','mode','seed','acknowledge'}:
        raise ValueError('无效部署请求')
    if raw.get('kernel_sha256')!=e.digest or raw['status']!='completed':
        raise ValueError('仅可部署当前模型已完成的实验')
    cfg=raw['config']
    r=next((x for x in recommend(raw)['result'] if x['opponent']==d.get('opponent')),None)
    if not r or not r['common_n']:raise ValueError('没有有效配对样本')
    row=next((x for x in r['ranked'] if x['policy']==d.get('policy')),None)
    if not row:raise ValueError('策略不属于所选实验')
    if (r['quality']!='supported' or row['policy']!=r['leader']) and d.get('acknowledge') is not True:
        raise ValueError('请确认采用样本领先或备选策略，不代表确定优势')
    mode=d.get('mode')
    seed=d.get('seed')
    if type(seed) is not int or not 0<=seed<2**32:raise ValueError('无效种子')
    expected=None
    if mode=='replay':
        game=next((g for g in raw['games'] if g['opponent']==r['opponent'] and g['policy']==row['policy'] and g['seed']==seed and g['valid']),None)
        if game is None:raise ValueError('没有对应的有效实验局')
        first=game['initial_server']
        expected={k:deepcopy(game[k]) for k in ('p1','p2','rallies','strokes','lengths','searches','rollouts','decisions')}
    elif mode=='independent':
        if cfg['seed']<=seed<cfg['seed']+cfg['games']:raise ValueError('独立演示请选实验种子范围外的种子')
        first=1
    else:raise ValueError('无效部署模式')
    config=dict(opponent=r['opponent'],policy=row['policy'],budget=cfg['budget'])
    proof=dict(source=source,source_status=raw['status'],source_config=deepcopy(cfg),kernel_sha256=e.digest,
               mode=mode,seed=seed,initial_server=first,config=config.copy(),quality=r['quality'],
               leader=r['leader'],rank=r['ranked'].index(row)+1,leader_evidence=deepcopy(r['ranked']),
               common_n=r['common_n'],target=r['target'],selected_evidence=deepcopy(row),expected=expected,
               acknowledged=d.get('acknowledge') is True)
    return config,proof

