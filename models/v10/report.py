from ensemble import *
def summarize(d):
    a=d[d.target_date<='2026-12-21']
    b=d[d.target_date>'2026-12-21']
    assert len(a)==42740 and a.target_date.nunique()==60 and b.target_date.nunique()==3
    rows=[]; paired=[]
    for label,q in [('main',a),('extra',b),('warm',a[a.target_date>=a.target_date.unique()[20]])]+list(a.groupby('regime')):
        daily={}
        for m in MODELS:
            row=dict(sample=label,model=m,days=q.target_date.nunique(),rows=len(q),unknown=(q.reason!='ok').sum(),events=q.hit.sum())
            for k in (1,3,5,10):
                u=q[q['rank_'+m]<=k]
                daily[m,k]=u.groupby('target_date').hit.sum().to_numpy()
                row.update({f'hits{k}':u.hit.sum(),f'picks{k}':len(u),f'precision{k}':u.hit.mean(),f'recall{k}':u.hit.sum()/max(1,q.hit.sum()),f'unknown{k}':u.reason.ne('ok').sum(),f'thin{k}':u.tier.eq('THIN').sum()})
            rows.append(row)
        if label=='main':
            idx=(np.random.default_rng(91).integers(0,60,(5000,12,1))+np.arange(5))%60
            for m in ['V10','adaptive_free']:
                for base in BASE+['equal','equal_locked']:
                    for k in (1,3,5,10):
                        diff=daily[m,k]-daily[base,k]
                        lo,hi=np.quantile(diff[idx].sum(axis=(1,2)),[.025,.975])
                        paired.append([m,base,k,diff.sum(),lo,hi,(diff>0).sum(),(diff<0).sum()])
    tab=pd.DataFrame(rows)
    tab.to_csv(R/'Axera-V10-Backtest.csv',index=False)
    ci=pd.DataFrame(paired,columns='model base k delta low95 high95 wins losses'.split())
    ci.to_csv(R/'paired.csv',index=False)
    print(tab[['sample','model','days','hits1','hits3','hits5','hits10','unknown3','thin3']].head(21).to_string(index=False))
    print(ci[ci.k==3].to_string(index=False))
def calibration(d):
    u=d[d.rank_V10<=10].copy()
    u['bucket']=pd.cut(u.rank_V10,[0,1,3,5,10],labels=['1','2-3','4-5','6-10'])
    summaries=[]
    for i,(day,x) in enumerate(u.groupby('target_date')):
        if i<20:continue
        past=u[u.target_date<day]
        p=(past.hit.sum()+1)/(len(past)+2)
        for bucket,g in x.groupby('bucket',observed=True):
            z=past[past.bucket==bucket]
            rate=(z.hit.sum()+10*p)/(len(z)+10)
            summaries.append([day,bucket,len(g),rate,g.hit.mean(),((g.hit-rate)**2).mean(),((g.hit-p)**2).mean()])
    c=pd.DataFrame(summaries,columns='day bucket count predicted observed brier flat_brier'.split())
    c.to_csv(R/'calibration.csv',index=False)
    s=c[c.day<='2026-12-21']
    print('Brier',*[np.average(s[v],weights=s['count']) for v in ['brier','flat_brier']])
if __name__=='__main__':
    d=pd.read_csv(R/'replay.csv.gz')
    summarize(d);calibration(d)
