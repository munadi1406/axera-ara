from pathlib import Path
import numpy as np,pandas as pd
from sklearn.preprocessing import StandardScaler
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.impute import SimpleImputer
ROOT=Path(__file__).resolve().parent
I=ROOT/'inputs';R=ROOT/'results';R.mkdir(exist_ok=True)
F='rank_V10 V3 V4 V9 votes breadth breadth_change dispersion thin failed breakout wick close_pos logfreq turnover shock'.split()
def features(top,d):
    d=d.sort_values(['ticker','date']).copy()
    if d.duplicated(['ticker','date']).any() or not (top.date<top.target_date).all():raise ValueError('Dates or keys')
    g=d.groupby('ticker')
    prev=g.high.transform(lambda x:x.shift().rolling(20,min_periods=10).max())
    med=g.value.transform(lambda x:x.shift().rolling(20,min_periods=10).median())
    d['failed']=((d.high>prev)&(d.close<=prev)).astype(float).where(prev.notna())
    d['breakout']=(d.close>prev).astype(float).where(prev.notna())
    d['wick']=(d.high-d[['open','close']].max(axis=1))/d.previous.replace(0,np.nan)
    d['close_pos']=((d.close-d.low)/(d.high-d.low).replace(0,np.nan)).fillna(.5)
    d['logfreq']=np.log1p(d.frequency)
    d['turnover']=np.log1p(med)
    d['shock']=np.log1p(d.value)-d.turnover
    x=top.merge(d,on=['date','ticker'],how='left',validate='1:1')
    if x.close.isna().any():raise ValueError('Missing OHLC')
    x['thin']=x.tier.eq('THIN').astype(int)
    x['votes']=x[['rank_V3','rank_V4','rank_V9']].le(3).sum(axis=1)
    x['dispersion']=np.log1p(x[['rank_V3','rank_V4','rank_V9']]).std(axis=1)
    b=x.groupby('date').breadth.first()
    x['breadth_change']=x.date.map(b-b.shift().rolling(5,min_periods=2).mean())
    x['risk']=x.thin.eq(1)|x.frequency.lt(100)|x.value.lt(50000000)|x.frequency.isna()|x.value.isna()
    x['weak_close']=x.failed.ne(0)|((x.wick>.04)&(x.close_pos<.5))
    return x
def score(t,q):
    train=t[t.reason.eq('ok')]
    if t.target_date.nunique()<20 or train.hit.nunique()<2:return np.full(len(q),np.nan)
    if t.target_date.max()>q.date.min():raise ValueError('Future labels')
    m=make_pipeline(SimpleImputer(strategy='median'),StandardScaler(),LogisticRegression(C=.05,max_iter=500))
    return m.fit(train[F],train.hit).predict_proba(q[F])[:,1]
def run(x):
    x=x.copy()
    for dt,q in x.groupby('target_date'):
        x.loc[q.index,'score']=score(x[x.target_date<dt],q)
    x=x[x.rank_V10<=3].copy()
    x['V10']=True
    x['signal']=x.score.ge(.15)
    x['liquidity']=~x.risk
    x['close_filter']=~x.weak_close
    x['V11']=x.signal & x.liquidity & x.close_filter
    x['status']=np.select([x.score.isna(),x.risk,x.weak_close,~x.signal],['WARMUP','WAIT_LIQUIDITY','WAIT_CLOSE','WAIT_SCORE'],default='WATCH_RESEARCH')
    return x
def metrics(x):
    rows=[]
    for label,q in [('main',x[x.target_date<='2026-12-21']),('extra',x[x.target_date>'2026-12-21'])]:
        q=q[q.score.notna()]
        for m in ['V10','signal','liquidity','close_filter','V11']:
            z=q[q[m]]
            rows.append(dict(period=label,model=m,days=q.target_date.nunique(),active=z.target_date.nunique(),picks=len(z),slots=len(q),coverage=len(z)/len(q),hits=z.hit.sum(),precision=z.hit.mean(),missed=q.hit.sum()-z.hit.sum(),unknown=(z.reason!='ok').sum(),thin=z.thin.sum(),risk=z.risk.sum(),failed=z.failed.sum()))
    return pd.DataFrame(rows)
if __name__=='__main__':
    x=features(pd.read_csv(I/'top10.csv'),pd.read_csv(I/'daily.csv.gz'))
    assert len(x)==630 and x.groupby('target_date').size().eq(10).all()
    z=run(x);z.to_csv(R/'decisions.csv',index=False)
    s=metrics(z);print(s.to_string(index=False));s.to_csv(R/'Axera-V11-Backtest.csv',index=False)
