from pathlib import Path
import math,numpy as np,pandas as pd
ROOT=Path(__file__).resolve().parent
I=ROOT/'inputs';R=ROOT/'results';R.mkdir(exist_ok=True)
CUTS=[5,10,15,30]
def tick(p):return 1 if p<200 else 2 if p<500 else 5 if p<2000 else 10 if p<5000 else 25
def cap(p):
    raw=p*(135 if p<=200 else 125 if p<=5000 else 120)
    return min(raw//(100*t)*t for t in (tick(p),tick(raw/100)))
def good(b):
    if b is None:return False
    o,h,l,c,v=b
    return 0<l<=min(o,c)<=max(o,c)<=h and 0<=v and math.isfinite(h+v)
def signal(b,k,p):
    a=[b.get(i) for i in range(0,k,5)]
    if not all(map(good,a)):return None
    c=a[-1][3];o=a[0][0];h=max(x[1] for x in a);l=min(x[2] for x in a)
    if h>cap(p):return None
    return dict(gap=o/p-1,move=c/o-1,room=cap(p)/c-1,fade=c/h-1,location=(c-l)/max(h-l,1),turn=np.log1p(sum(x[4]*x[3] for x in a)),lastvol=np.log1p(a[-1][4]),lastret=c/a[-1][0]-1,wide=(h-l)/p,signal=c,step=tick(p)/c)
def simulate(b,k,p,c,stress=False):
    delay,slip,vol,buy,sell=(15,2,20000,.0025,.0035) if stress else (5,1,10000,.0015,.0025)
    t=tick(p);s=k+delay
    a=b.get(s)
    if not good(a):return ('missing',np.nan,np.nan,np.nan)
    def skip():return ('no_fill',0.,np.nan,np.nan)
    entry=a[0]+slip*t
    if a[4]<vol or entry>a[1] or entry>c*1.01 or entry>=cap(p):return skip()
    tp=math.ceil(entry*105/(100*t))*t
    sl=math.floor(entry*97/(100*t))*t
    def unknown():return ('unknown',np.nan,entry,np.nan)
    def result(label,price):
        return (label,price*(1-sell)/(entry*(1+buy))-1,entry,price)
    for i in range(s,s+30,5):
        r=b.get(i)
        if not good(r) or r[1]>cap(p):return unknown()
        o,h,l,cl,v=r
        if v==0:continue
        if l<=sl:
            if v<vol:return unknown()
            return result('both_stop' if h>=tp else 'stop',min(sl,o)-slip*t)
        if h>=tp and v>=vol and i>s:return result('tp',tp-slip*t)
        if i==s+25 and v>=vol:return result('timeout',cl-slip*t)
    return unknown()
def make():
    d=pd.read_csv(I/'daily.csv.gz');b=pd.read_csv(I/'bars.csv.gz');v=pd.read_csv(I/'v12.csv')
    selected=set(zip(v.loc[v.selected,'target_date'],v.loc[v.selected,'ticker']))
    short=set(zip(v.target_date,v.ticker))
    assert not b.duplicated(['day','ticker','minute']).any()
    days=sorted(d.day.unique());prev=dict(zip(days[1:],days))
    daily={(x.day,x.ticker):x for x in d.itertuples()}
    bars={}
    for day,t,m,*row in b.itertuples(index=False,name=None):
        bars.setdefault((day,t),{})[m-600]=row
    out=[]
    for (day,t),a in bars.items():
        prior=daily.get((prev[day],t));y=daily.get((day,t))
        if not prior or not y or prior.board not in ['Utama','Pengembangan','Ekonomi Baru'] or prior.close<50 or prior.close!=y.previous or prior.volume<=0:continue
        p=prior.close
        for k in CUTS:
            f=signal(a,k,p)
            if f is None:continue
            future=[a.get(i) for i in range(k,k+15,5)]
            pull=float(min(z[2] for z in future)<=f['signal']*.98) if all(good(z) and z[4]>0 for z in future) else np.nan
            row=dict(day=day,ticker=t,k=k,ref=p,prevret=p/max(1,prior.previous)-1,prevvalue=np.log1p(prior.value),v12=(day,t) in selected,shortlist=(day,t) in short,pull=pull,**f)
            for stress,prefix in [(False,''),(True,'stress_')]:
                res=simulate(a,k,p,f['signal'],stress)
                row.update({prefix+n:r for n,r in zip(['outcome','net','entry','exit'],res)})
            out.append(row)
    x=pd.DataFrame(out)
    x.to_csv(R/'panel.csv.gz',index=False,compression={'method':'gzip','compresslevel':1})
    print(len(x),x.day.nunique(),x.ticker.nunique(),x.groupby('k').v12.sum(),x.outcome.value_counts())
if __name__=='__main__':make()
