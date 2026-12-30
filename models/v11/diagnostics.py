from daily import *
def intraday():
    q=pd.read_csv(I/'test_predictions.csv.gz')
    assert not q.duplicated(['day','checkpoint','ticker']).any()
    t=np.select([q.reference<200,q.reference<500,q.reference<2000,q.reference<5000],[1,2,5,10],default=25)
    ok=q.tier.isin(['MID','LIQUID'])&q.distance_cap.ge(.05)&q.tick_pct.le(.01)&q.rvol.ge(1)&q.vwap_dist.ge(0)&q.signal_price.ge(50)&(t/q.signal_price<=.01)
    x=q[ok].sort_values(['day','checkpoint','v5_ara','ticker'],ascending=[True,True,False,True]).groupby(['day','checkpoint']).head(3).copy()
    assert len(x)==180 and x.groupby('checkpoint').filled.sum().tolist()==[21,20,20]
    x['base']=True
    x['liquid']=x.log_value.ge(np.log1p(50000000))&x.cost_floor.le(.02)
    x['strength']=x.pullback.ge(-.02)&x.close_location.ge(.6)
    x['combined']=x.liquid&x.strength
    rows=[]
    for checkpoint,z in [('all',x)]+list(x.groupby('checkpoint')):
        for rule in ['base','liquid','strength','combined']:
            s=z[z[rule]]
            rows.append(dict(checkpoint=checkpoint,rule=rule,n=len(s),fills=s.filled.sum(),no_fill=s.reason.eq('no_fill').sum(),unknown=s.net.isna().sum(),positive=(s.filled&s.net.gt(0)).sum(),net_per_pick=s.net.fillna(-.03).mean(),stress=s.stress_net.fillna(-.03).mean(),known_fill_net=s[s.filled].net.mean(),optimistic_zero=s.net.fillna(0).mean()))
    tab=pd.DataFrame(rows);print(tab.head(4).to_string(index=False))
    tab.to_csv(R/'intraday.csv',index=False)
    x.to_csv(R/'intraday_picks.csv',index=False)
def bootstrap():
    d=pd.read_csv(R/'decisions.csv')
    q=d[d.score.notna() & d.target_date.le('2026-12-21')]
    dates=sorted(q.target_date.unique())
    assert len(dates)==40
    idx=(np.random.default_rng(11).integers(0,40,(5000,8,1))+np.arange(5))%40
    rows=[]
    for m in ['V10','signal','liquidity','close_filter','V11']:
        v=q[q[m]].groupby('target_date').hit.agg(['sum','size']).reindex(dates,fill_value=0).to_numpy()
        b=v[idx].sum(axis=(1,2))
        p=b[:,0]/np.maximum(b[:,1],1)
        if m=='V10':base=p
        rows.append([m,*np.quantile(p,[.025,.975]),*np.quantile(p-base,[.025,.975])])
    tab=pd.DataFrame(rows,columns='model low high delta_low delta_high'.split())
    tab.to_csv(R/'bootstrap.csv',index=False);print(tab)
    print(q.groupby('regime').agg(n=('hit','size'),hits=('hit','sum'),picks=('V11','sum')))
if __name__=='__main__':intraday();bootstrap()
