from strategy import *
def summarize(q):
    f=q[q.net.notna()&q.outcome.ne('no_fill')]
    return dict(picks=len(q),days=q.day.nunique(),fills=len(f),no_fill=q.outcome.eq('no_fill').sum(),unknown=q.net.isna().sum(),wins=f.net.gt(0).sum(),tp_hits=f.outcome.eq('tp').sum(),stops=f.outcome.isin(['stop','collision']).sum(),timeout=f.outcome.eq('time').sum(),collisions=f.outcome.eq('collision').sum(),net_fill=f.net.mean(),net_pick=q.net.fillna(-.03).mean(),zero_unknown=q.net.fillna(0).mean(),stress_pick=q.stress.fillna(-.03).mean(),stress_unknown=q.stress.isna().sum())
def choose(t,start):
    assert t.day.max()<start
    stats=[]
    for j,q in t.groupby('id'):
        m=summarize(q)
        score=min(m['net_pick'],m['stress_pick'])
        stats.append((j,score,m['fills'],m['days']))
    eligible=[r for r in stats if r[2]>=10 and r[3]>=8]
    j,s,n,days=max(eligible or stats,key=lambda r:(r[1],-r[0]))
    return int(j),s,bool(eligible and s>0)
def run():
    dates=sorted(pd.read_csv(I/'daily.csv.gz').day.unique())[-60:]
    x=pd.read_csv(R/'grid.csv.gz')
    assert set(x.id)==set(range(48))
    x['fold']=x.day.map({d:(i-20)//10+1 for i,d in enumerate(dates)})
    broad=x[x['rank']<=3];picks=[];logs=[];grid=[]
    for rule in RULES:
        b=broad[broad.rule==rule]
        for j,g in b[b.fold>0].groupby('id'):
            grid.append(dict(rule=rule,id=j,tp=PARAM[j][0],sl=PARAM[j][1],hold=PARAM[j][2],**summarize(g)))
        for i in range(1,5):
            start=dates[20+(i-1)*10];train=b[b.day<start]
            j,score,go=choose(train,start)
            logs.append(dict(rule=rule,fold=i,start=start,train_end=train.day.max(),id=j,tp=PARAM[j][0],sl=PARAM[j][1],hold=PARAM[j][2],train_score=score,pass_gate=go))
            for cohort,z in [('broad',b),('V12',x[x.v12 & x.rule.eq(rule)])]:
                for method,param in [('walk',j),('fixed',PARAM.index((5,3,30)))]:
                    p=z[z.fold.eq(i)&z.id.eq(param)].copy()
                    picks.append(p.assign(cohort=cohort,method=method,passed=go))
    p=pd.concat(picks)
    p.to_csv(R/'trials.csv',index=False)
    pd.DataFrame(logs).to_csv(R/'selection.csv',index=False)
    g=pd.DataFrame(grid);g.to_csv(R/'grid_summary.csv',index=False)
    rows=[]
    for (c,m,r),q in p.groupby(['cohort','method','rule']):
        a=summarize(q)
        daily=q.assign(ret=q.net.fillna(-.03)).groupby('day').ret.agg(['sum','size']).reindex(dates[-40:],fill_value=0).to_numpy()
        ix=(np.random.default_rng(14).integers(0,40,(5000,8,1))+np.arange(5))%40
        boot=daily[ix].sum((1,2));interval=np.nanquantile(boot[:,0]/np.where(boot[:,1]>0,boot[:,1],np.nan),[.025,.975])
        rows.append(dict(cohort=c,method=m,rule=r,**a,low95=interval[0],high95=interval[1]))
    tab=pd.DataFrame(rows)
    tab.to_csv(R/'Axera-V14-Backtest.csv',index=False)
    print(tab[['cohort','method','rule','picks','fills','unknown','wins','net_fill','net_pick','stress_pick','low95','high95']].to_string(index=False))
    print(pd.DataFrame(logs).to_string(index=False));print('positive base, both', (g.net_pick>0).sum(),((g.net_pick>0)&(g.stress_pick>0)).sum())
if __name__=='__main__':run()
