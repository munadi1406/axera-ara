from v12 import *
def stats(d):
    rows=[];paired=[]
    for scope,q in [('main',d[d.target_date<='2026-12-21']),('extra',d[d.target_date>'2026-12-21'])]:
        for target in TARGET+['clean5']:
            bench=None
            for m in ['V10','V11','base','anom','full','utility','fixed','V12']:
                if m=='V10':s=q[q.rank_V10<=3]
                elif m=='V11':s=q[q.rank_V10.le(3)&q.base_ara.ge(.15)&~q.risk&~q.weak_close]
                elif m=='V12':s=q[q.selected]
                elif m=='fixed':s=q[q.rank_risk.le(3)&q.utility.ge(.2)&~q.risk]
                elif m=='utility':s=q[q.rank_risk<=3]
                else:
                    c=m+'_'+('up5' if target=='clean5' else target)
                    s=q.sort_values(['target_date',c,'ticker'],ascending=[True,target=='down3',True]).groupby('target_date').head(3)
                hit=(s[target].eq(1)&usable(s,target))
                dates=q.target_date.unique()
                rows.append(dict(period=scope,target=target,method=m,days=len(dates),active_days=s.target_date.nunique(),picks=len(s),hits=hit.sum(),rate=hit.mean(),unverified=(~usable(s,target)).sum(),thin=s.thin.sum(),coverage=len(s)/(3*len(dates)),down3=(s.down3.eq(1)&s.valid).sum(),both5down3=(s.down3.eq(1)&s.up5.eq(1)&s.valid).sum()))
                if scope=='main':
                    ix=(np.random.default_rng(12).integers(0,40,(5000,8,1))+np.arange(5))%40
                    a=hit.groupby(s.target_date).agg(['sum','size']).reindex(dates,fill_value=0).to_numpy()[ix].sum((1,2))
                    rate=a[:,0]/np.where(a[:,1]>0,a[:,1],np.nan)
                    if m=='V10':bench=rate
                    paired.append([target,m,*np.nanquantile(rate-bench,[.025,.975])])
    pd.DataFrame(paired,columns=['target','method','delta_low','delta_high']).to_csv(R/'intervals.csv',index=False)
    return pd.DataFrame(rows)
if __name__=='__main__':
    d=pd.read_csv(R/'predictions.csv')
    s=stats(d)
    s.to_csv(R/'Axera-V12-Backtest.csv',index=False)
    print(s[s.period=='main'].pivot(index='target',columns='method',values='hits'))
    print(s[s.target=='up5'].to_string(index=False))
    print(d.groupby(d.target_date.le('2026-12-21')).available.sum())
