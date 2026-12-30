"""Offline AXERA V10. Only past dates update the weights."""
import numpy as np,pandas as pd
from pathlib import Path
ROOT=Path(__file__).resolve().parent
R=ROOT/'results'
BASE=['V3','V4','V9']
MODELS=BASE+['equal','equal_locked','adaptive_free','V10']
INPUT='date target_date ticker tier breadth V3 V4 V9'.split()
TIERS=['THIN','MID','LIQUID']
def weights(history,regime,tier):
    # Each row stores hits and counts for each model's previous Top 3.
    h=np.zeros(3); n=np.zeros(3)
    for reg,stats in history[-20:]:
        w=1.0 if reg==regime else .5
        h+=w*(stats['all'][0]+stats[tier][0])
        n+=w*(stats['all'][1]+stats[tier][1])
    p=(h+3)/(n+15)
    z=np.exp(4*(p-p.max()))
    return z/z.sum()
def rank_day(x,hist):
    if set(x)!=set(INPUT) or x.empty or x.isna().any().any() or x.ticker.duplicated().any() or len(x)<10:raise ValueError('Bad cross section')
    if x.target_date.nunique()!=1 or x.date.nunique()!=1 or not (x.date<x.target_date).all() or x.breadth.nunique()!=1 or not x.breadth.between(0,1).all() or not x.tier.isin(TIERS).all() or not np.isfinite(x[BASE]).all().all():raise ValueError('Invalid input')
    x=x.sort_values('ticker').reset_index(drop=True)
    b=x.breadth.iloc[0]
    reg='weak' if b<.35 else ('strong' if b>.5 else 'neutral')
    ranks=x[BASE].rank(method='first',ascending=False).to_numpy()
    # Bounded reciprocal ranks keep the three score scales comparable.
    u=1/(3+ranks)
    W=np.stack([weights(hist,reg,t) for t in TIERS])
    x['regime']=reg
    w=W[pd.Categorical(x.tier,categories=TIERS).codes]
    x[['weight_'+m for m in BASE]]=w
    x['equal']=u.mean(axis=1)
    x['adaptive_free']=(u*w).sum(axis=1)
    locked=(ranks[:,1]<=10).astype(float)
    x['equal_locked']=locked+x.equal
    x['V10']=locked+x.adaptive_free
    for m in MODELS:x['rank_'+m]=x[m].rank(method='first',ascending=False).astype(int)
    return x
def update(x):
    picks=x[['rank_'+m for m in BASE]].to_numpy()<=3
    stats={}
    for t in TIERS+['all']:
        z=picks if t=='all' else picks&(x.tier.to_numpy()==t)[:,None]
        stats[t]=((z*x.hit.to_numpy()[:,None]).sum(0),z.sum(0))
    return (x.regime.iloc[0],stats)
def replay(d):
    history=[]; out=[]; last=None
    for day,q in d.groupby('target_date',sort=True):
        if last is not None and last>q.date.iloc[0]:raise ValueError('Outcome not yet known')
        x=rank_day(q[INPUT],history)
        if not q.hit.isin([0,1]).all() or (q.hit.eq(1)&q.reason.ne('ok')).any():raise ValueError('Invalid labels')
        x=x.merge(q[['ticker','hit','reason']],on='ticker',validate='1:1')
        history.append(update(x));out.append(x);last=day
    return pd.concat(out,ignore_index=True)
def read():
    return pd.read_csv(ROOT/'panel.csv.gz',parse_dates=['date','target_date'],float_precision='round_trip')
if __name__=='__main__':
    x=replay(read())
    x.to_csv(R/'replay.csv.gz',index=False)
    x[x.rank_V10<=10].sort_values(['target_date','rank_V10']).to_csv(R/'top10.csv',index=False)
