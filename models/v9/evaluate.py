from rank import R,F,K,GROUPS
import pandas as pd,numpy as np,lightgbm as lgb
from sklearn.metrics import average_precision_score
def top(d,col,n=10):
    return d.sort_values(['target_date',col,'ticker'],ascending=[True,False,True]).groupby('target_date').head(n).copy()
def evaluate(d):
    assert len(d)==42740 and not d.duplicated(K).any() and (d.date<d.target_date).all()
    assert d.loc[d.reason.ne('ok'),'hit'].sum()==0
    models=['V3','V4','V9','V9_walk']+[c for c in d if c.startswith('without_')]
    assert not d[models].isna().any().any()
    rows=[]; picks=[]; paired=[]
    for scope,q in [('all',d),('mid_liquid',d[d.tier!='THIN'])]+[(f'fold{i}',d[d.fold==i]) for i in (1,2,3)]:
        v=q[q.reason=='ok']
        daily={}
        for col in models:
            s=top(q,col)
            s['rank']=s.groupby('target_date').cumcount()+1
            if scope=='all':picks.append(s[K+['tier','reason','hit','rank']].assign(model=col))
            x=dict(scope=scope,model=col,days=q.target_date.nunique(),candidates=len(q),verified=len(v),events=v.hit.sum(),AP=average_precision_score(v.hit,v[col]))
            for k in [1,3,5,10]:
                h=s[s['rank']<=k]
                daily[col,k]=h.groupby('target_date').hit.sum().to_numpy()
                x.update({f'hits{k}':h.hit.sum(),f'precision{k}':h.hit.mean(),f'recall{k}':h.hit.sum()/v.hit.sum(),f'unknown{k}':(h.reason!='ok').sum()})
            rows.append(x)
        if scope=='all':
            idx=(np.random.default_rng(91).integers(0,60,(5000,12,1))+np.arange(5))%60
            for m in ['V9','V9_walk']:
                for b in ['V3','V4']:
                    for k in (1,3,5,10):
                        diff=daily[m,k]-daily[b,k]
                        lo,hi=np.quantile(diff[idx].sum(axis=(1,2)),[.025,.975])
                        paired.append(dict(model=m,baseline=b,k=k,delta_hits=diff.sum(),low95=lo,high95=hi))
    pd.DataFrame(rows).to_csv(R/'Axera-V9-Backtest.csv',index=False)
    pd.DataFrame(paired).to_csv(R/'paired.csv',index=False)
    pd.concat(picks).to_csv(R/'top10.csv',index=False)
    d.groupby(['fold','reason']).size().to_csv(R/'audit.csv')
    print(pd.DataFrame(rows).iloc[:13][['scope','model','verified','events','AP','hits1','hits3','hits5','hits10','unknown3']].to_string(index=False),flush=True)
    print(pd.DataFrame(paired).to_string(index=False),flush=True)
def contributions(d):
    m=lgb.Booster(model_file=str(R/'fold1.txt'))
    assert m.feature_name()==F
    X=d[F].to_numpy(copy=True)
    assert np.allclose(m.predict(X,num_threads=3),d.V9)
    rng=np.random.default_rng(91)
    spans=[np.asarray(ix) for ix in d.groupby('target_date').indices.values()]
    orders=[np.concatenate([rng.permutation(ix) for ix in spans]) for _ in range(3)]
    assert all(np.array_equal(d.target_date.values,d.target_date.values[ix]) for ix in orders)
    base=top(d,'V9',3).hit.sum()
    rows=[]
    for j,f in enumerate(F):
        old=X[:,j].copy()
        counts=[]
        for ix in orders:
            X[:,j]=old[ix]
            d['permuted']=m.predict(X,num_threads=3)
            counts.append(int(top(d,'permuted',3).hit.sum()))
        X[:,j]=old
        rows.append(dict(feature=f,group=next(g for g,v in GROUPS.items() if f in v.split()),gain=m.feature_importance('gain')[j],base_hits=base,trial1=counts[0],trial2=counts[1],trial3=counts[2],delta=base-np.mean(counts)))
    pd.DataFrame(rows).sort_values('delta',ascending=False).to_csv(R/'features.csv',index=False)
if __name__=='__main__':
    d=pd.read_pickle(R.parent/'test.pkl')
    evaluate(d)
    contributions(d)
