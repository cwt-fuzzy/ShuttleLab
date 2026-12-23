"""Single source for rally scoring. Absolute player IDs are always 1 and 2."""
def game_over(score):
    a,b=score
    return max(a,b)>=30 or (max(a,b)>=21 and abs(a-b)>=2)

def award(score,winner,hitter):
    if winner not in (1,2) or hitter not in (1,2) or game_over(score):
        raise ValueError("invalid point award")
    after=list(score)
    after[winner-1]+=1
    return dict(winner=winner,loser=3-winner,last_hitter=hitter,
                terminal='HIT_WIN' if winner==hitter else 'RECV_WIN',
                visual='in' if winner==hitter else 'out',
                score_before=list(score),score_after=after,next_server=winner,
                game_over=game_over(after))
