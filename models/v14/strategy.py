from engine import I,R,good,tick,cap
import pandas as pd,numpy as np,math,itertools
PARAM=list(itertools.product([1,2,3,5],[1,1.5,2,3],[15,30,60]))
RULES=['breakout','rebound','mean_reversion']
def signals(a,p):
    # First eligible signal per rule, based only on completed bars.
    seen=set();seq=[]
    for k in range(5,31,5):
        b=a.get(k-5)
        if not good(b) or b[1]>cap(p):break
        seq.append(b)
        o,h,l,c,v=b
        if k<10 or v<10000 or c<50 or tick(p)/c>.01 or cap(p)<1.06*c:continue
        prior=seq[:-1]; peak=max(r[1] for r in prior);prev=prior[-1][3]
        if c>peak and c>o:rule='breakout'
        elif k>=15 and prev<=.98*peak and c>prev and c>o and c<=peak and c>=p:rule='rebound'
        elif prev<=.98*p and c>prev and c>o and c<p:rule='mean_reversion'
        else:continue
        if rule not in seen:
            seen.add(rule);yield rule,k,c
def simulate(a,k,c,p,tp,sl,hold,stress=False):
    delay,n,vol,fb,fs=(15,2,20000,.0025,.0035) if stress else (5,1,10000,.0015,.0025)
    s=k+delay;t=tick(p);b=a.get(s)
    if not good(b) or b[1]>cap(p):return 'missing',np.nan
    e=b[0]+n*t
    if b[4]<vol or e>min(c*1.01,b[1]) or e>=cap(p):return 'no_fill',0.
    limit=math.ceil(e*(100+tp)/(100*t))*t
    stop=math.floor(e*(100-sl)/(100*t))*t
    net=lambda px:(px-n*t)*(1-fs)/(e*(1+fb))-1
    for m in range(s,s+hold,5):
        z=a.get(m)
        if not good(z) or z[1]>cap(p):return 'unknown',np.nan
        o,h,l,last,v=z
        if v<=0:continue
        if l<=stop:
            if v<vol:return 'unknown',np.nan
            return ('collision' if h>=limit else 'stop'),net(min(o,stop))
        if m>s and h>=limit and v>=vol:return 'tp',net(limit)
        if m==s+hold-5 and v>=vol:return 'time',net(last)
    return 'unknown',np.nan
def generate():
    d=pd.read_csv(I/'daily.csv.gz');b=pd.read_csv(I/'bars.csv.gz')
    assert not b.duplicated(['day','ticker','minute']).any()
    v=pd.read_csv(I/'v12.csv').query('selected')
    shortlist=set(zip(v.target_date,v.ticker))
    dates=sorted(d.day.unique());prior=dict(zip(dates[1:],dates))
    rows={(x.day,x.ticker):x for x in d.itertuples()}
    bars={}
    for day,t,m,*z in b.itertuples(index=False,name=None):bars.setdefault((day,t),{})[m-600]=z
    candidates=[]
    for (day,t),a in bars.items():
        old=rows.get((prior[day],t));y=rows.get((day,t))
        if not old or not y or old.close!=y.previous or old.close<50 or old.value<50000000 or old.board not in ['Pengembangan','Utama','Ekonomi Baru']:continue
        for rule,k,c in signals(a,old.close):
            candidates.append((day,t,rule,k,c,old.close,old.value,(day,t) in shortlist))
    q=pd.DataFrame(candidates,columns='day ticker rule k price ref value v12'.split()).sort_values(['day','rule','k','value','ticker'],ascending=[True,True,True,False,True])
    q['rank']=q.groupby(['day','rule']).cumcount()+1
    q.to_csv(R/'signals.csv',index=False)
    results=[]
    for r in q[(q['rank']<=3)|q.v12].itertuples():
        for j,par in enumerate(PARAM):
            args=(bars[r.day,r.ticker],r.k,r.price,r.ref,*par)
            results.append((r.day,r.ticker,r.rule,r.k,r.rank,r.v12,j,*par,*simulate(*args),*simulate(*args,True)))
    x=pd.DataFrame(results,columns='day ticker rule k rank v12 id tp sl hold outcome net stress_outcome stress'.split())
    x.to_csv(R/'grid.csv.gz',index=False)
    print(len(q),len(x),q.groupby('rule').v12.sum())
if __name__=='__main__':generate()
