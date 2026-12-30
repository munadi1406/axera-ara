"""Score one complete research session from precomputed component scores."""
from ensemble import *
import argparse
def score(x,past):
    if not past.empty and (past.target_date.max()>x.date.min() or past.target_date.max()>=x.target_date.min()):
        raise ValueError('Outcomes must be available by feature date')
    hist=[update(g) for _,g in past.groupby('target_date',sort=True)]
    return rank_day(x,hist).sort_values('rank_V10')
if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('scores')
    p.add_argument('--history',default=R/'replay.csv.gz')
    args=p.parse_args()
    x=pd.read_csv(args.scores,parse_dates=['date','target_date'],float_precision='round_trip')
    h=pd.read_csv(args.history,parse_dates=['date','target_date'])
    q=score(x,h[h.target_date<x.target_date.min()])
    print(q[['target_date','rank_V10','ticker','tier','regime','weight_V3','weight_V4','weight_V9']].head(10).to_csv(index=False))
