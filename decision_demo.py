# -*- coding: utf-8 -*-
"""Readable command-line demonstration of the actual exported 3D event contract."""
from decision_engine import *
import argparse

ZH={'NET':'网前球','LIFT':'挑球','CLEAR':'高远球','ATTACK':'攻击球','DROP':'吊球','DRIVE':'平抽','SERVE':'发球',
    'Balanced':'均衡','Attack':'进攻','Control':'控制','Adaptive':'智能决策','Markov':'马尔可夫',
    **{z+' focus':v+'侧重' for z,v in zip(LABELS,['网前球','挑球','高远球','攻击球','吊球','平抽'])}}
def show_dist(d):
    return ' | '.join(f'{ZH.get(z,z)} {p:.1%}' for z,p in sorted(d.items(),key=lambda x:-x[1]) if p>0)
def main():
    ap=argparse.ArgumentParser(description='ShuttleLab 单回合智能战术决策演示')
    ap.add_argument('--opponent',choices=STYLES,default=None)
    ap.add_argument('--seed',type=int,default=6103)
    ap.add_argument('--game',action='store_true',help='simulate 21-point game and export JSON')
    a=ap.parse_args()
    opp=a.opponent
    if opp is None:
        print('选择虚拟对手类型：1 均衡  2 进攻  3 控制')
        try: k=input('请输入 1/2/3（回车=1）：').strip() or '1'
        except EOFError:k='1'
        if k not in ['1','2','3']:raise SystemExit('请输入有效编号')
        opp=STYLES[int(k)-1]
    e=Engine();pl=e.planning(opp,2048,4101)
    print(f'P1：智能战术决策 | P2：{ZH[opp]}型虚拟对手')
    print(f'MC规划：{pl["rollouts"]:,} 次模型内试验；规划种子 4101；实际对抗种子 {a.seed}')
    out=ROOT/'results_v2_decision';out.mkdir(exist_ok=True)
    if a.game:
        g=e.trace_game(opp,'Adaptive',a.seed,pl)
        dump(out/'demo_game.json',g)
        for r in g['rallies']:print(f'第 {r["rally"]:2} 回合: {len(r["strokes"]):2} 拍 | P{r["winner"]} 得分 | 比分 {r["score_after"]}')
        print('比赛结束：',g['score_final']);print('结果：',out/'demo_game.json')
        return
    r=e.trace_rally(0,opp,'Adaptive',np.random.default_rng(a.seed),pl)
    for ev in r['strokes']:
        print(f'\n第 {ev["stroke"]:02} 拍 | P{ev["hitter"]} | {ZH[ev["type"]]} | {ev["state"]}')
        if ev['outcome']!='continue':
            print(f'   回合结束：{ev["outcome"]} 得分（由模型终止事件决定）');continue
        if 'opponent_prediction' in ev:
            print('   AI预测对手下一拍（条件于回合继续）：'+show_dist(ev['opponent_prediction']))
        if 'decision' in ev:
            d=ev['decision']; print('   MC候选战术评估：')
            for z,p in sorted(d['candidate_win_probability'].items(),key=lambda x:-x[1]):
                print(f'      {ZH[z]:8}  {p:.2%}')
            print('   选择：'+ZH[d['selected_strategy']])
        print('   下一拍实际采样：'+ZH[ev['sampled_next_type']])
    dump(out/'demo_rally.json',{'schema':SCHEMA,'opponent':opp,'kernel_sha256':e.digest,'seed':a.seed,'rally':r})
    print('\n事件记录：',out/'demo_rally.json')
if __name__=='__main__':main()
