from engine import *
def stats(q,group,k):
    f=q[q.entry.notna()&q.net.notna()]
    return dict(group=group,minute=k,n=len(q),days=q.day.nunique(),fills=len(f),no_fill=q.outcome.eq('no_fill').sum(),unknown=q.net.isna().sum(),tp=f.outcome.eq('tp').sum(),sl=f.outcome.isin(['stop','both_stop']).sum(),timeout=f.outcome.eq('timeout').sum(),positive=f.net.gt(0).sum(),tp_per_fill=f.outcome.eq('tp').mean(),net_per_fill=f.net.mean(),net_per_pick=q.net.fillna(-.03).mean(),stress_per_pick=q.stress_net.fillna(-.03).mean(),stress_unknown=q.stress_net.isna().sum())
def report(x):
    s=x[x.v12].copy()
    common=s[s.groupby(['day','ticker']).k.transform('size')==4]
    rows=[]
    for group,q in [('V12',s),('volume_confirmed',s[s.lastvol>0]),('matched',common),('V12_gate',s[s.watch]),('V12_gap_5',s[s.gap_alert]),('V12_gap_under5',s[~s.gap_alert]),('all_gate',x[x.watch]),('all',x)]:
        for k in CUTS:rows.append(stats(q[q.k==k],group,k))
    rules=[]
    for day in sorted(x.day.unique()):
        past=s[s.day<day]
        if past.day.nunique()<10:continue
        avg=past.groupby('k').net.mean()
        if len(avg)!=4:continue
        k=avg.idxmax()
        rules.append((day,k,avg.max()))
    rule=pd.DataFrame(rules,columns=['day','best','prior_net'])
    rule.to_csv(R/'timing.csv',index=False)
    z=s.merge(rule,on='day')
    rows.append(stats(z[z.k==z.best],'adaptive',0))
    for k in CUTS:rows.append(stats(z[z.k==k],'same_days',k))
    tab=pd.DataFrame(rows)
    tab.to_csv(R/'Axera-V13-Backtest.csv',index=False)
    print(tab[['group','minute','n','fills','tp','sl','timeout','positive','net_per_fill','net_per_pick']].to_string(index=False))
    print('TP labels',pd.crosstab(s.k,s.outcome))
    print('gap',s[s.k==5].gap_alert.sum())
    metrics=[]
    for name in ['win','pull','fill']:
        for subset,d in [('all',x),('v12',s)]:
            d=d[d[name].notna()]
            metrics.append([name,subset,len(d),d[name].mean(),d['p_'+name].mean(),((d[name]-d['p_'+name])**2).mean()])
    print(pd.DataFrame(metrics))
    pd.DataFrame(metrics,columns='target sample n observed predicted brier'.split()).to_csv(R/'summary_metrics.csv',index=False)
if __name__=='__main__':report(pd.read_csv(R/'oos.csv.gz'))
