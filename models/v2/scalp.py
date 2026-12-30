"""Research on complete five-minute opening windows only. All dates in Jakarta local time."""
import glob,json,os,datetime as dt,math
import numpy as np,pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.preprocessing import StandardScaler
from sklearn.pipeline import make_pipeline
from sklearn.metrics import roc_auc_score
from joblib import dump
def tick(p):return 1 if p<200 else 2 if p<500 else 5 if p<2000 else 10 if p<5000 else 25
def ceil(p):return math.ceil(p/tick(p))*tick(p)
def floor(p):return math.floor(p/tick(p))*tick(p)
def run():
    rows=[];files=glob.glob('bars/*5m.json');lookup={}
    for path in sorted(files):
        q=json.load(open(path));t=q['meta']['symbol'].split('.')[0]
        if not t.isalpha() or len(t)!=4:continue
        b=q['indicators']['quote'][0]
        stamp=np.array(q['timestamp'],dtype='int64')+7*3600
        mask=(stamp%86400>=32700)&(stamp%86400<=36900)
        stamp=stamp[mask]
        ohlcv=np.array([b[c] for c in ['open','high','low','close','volume']],dtype=float).T[mask]
        days,start,n=np.unique(stamp//86400,return_index=True,return_counts=True)
        for epoch,i,count in zip(days,start,n):
            if count!=15 or not np.array_equal(stamp[i:i+15]%86400,32700+300*np.arange(15)):continue
            day=dt.date(1970,1,1)+dt.timedelta(days=int(epoch))
            x=ohlcv[i:i+15]
            if not np.isfinite(x).all():continue
            if np.any(x[:3]<=0) or np.any(x[:,:4]<=0) or x[3,4]<=0 or np.any(x[:,1]<x[:,2]) or np.any(x[:,1]<np.maximum(x[:,0],x[:,3])) or np.any(x[:,2]>np.minimum(x[:,0],x[:,3])):continue
            a=x[:3];o=a[0,0];c=a[-1,3];hi=max(a[:,1]);lo=min(a[:,2])
            if c<50:continue
            vwap=np.average(a[:,1:4].mean(axis=1),weights=a[:,4])
            features=[c/o-1,hi/lo-1,c/vwap-1,np.log1p((a[:,4]*a[:,3]).sum()),a[-1,4]/a[:,4].sum(),(c-lo)/max(hi-lo,1),tick(c)/c]
            entry=x[3,0]+tick(x[3,0]);tp=ceil(entry*1.02);sl=floor(entry*.99)
            exitprice=x[-1,3];reason='time';ambiguous=0
            for op,h,l,cl,v in x[3:]:
                if v<=0:continue
                if l<=sl:
                    exitprice=min(sl,op);reason='stop';ambiguous=int(h>=tp and op<tp);break
                if h>=tp:exitprice=tp;reason='tp';break
            exitprice=max(1,exitprice-tick(exitprice-.01))
            ret=exitprice*.9975/(entry*1.0015)-1
            rows.append([str(day),t,*features,entry,exitprice,reason,int(reason=='tp'),ambiguous,ret])
    f=['move','range','vs_vwap','log_value','last_share','location','tick_cost']
    df=pd.DataFrame(rows,columns=['day','ticker',*f,'entry','exit','reason','hit','both','net'])
    df=df.sort_values(['day','ticker']);d=sorted(df.day.unique());assert len(d)>=30
    def fit(x):return make_pipeline(StandardScaler(),LogisticRegression(C=.2,max_iter=500)).fit(x[f],x.hit)
    a=df[df.day<d[-20]];b=df[df.day>=d[-20]].copy()
    model=fit(a);b['p_tp']=model.predict_proba(b[f])[:,1]
    b=b.sort_values(['day','p_tp'],ascending=[True,False]);top=b.groupby('day').head(3)
    def stats(q):return dict(n=len(q),tp=int(q.hit.sum()),net_positive=int((q.net>0).sum()),mean_net=float(q.net.mean()),both=int(q.both.sum()),median_net=float(q.net.median()))
    summary=dict(files=len(files),symbols=df.ticker.nunique(),sessions=len(d),start=d[0],test_start=d[-20],end=d[-1],train=stats(a),test=stats(b),top3=stats(top),auc=roc_auc_score(b.hit,b.p_tp))
    print(summary,flush=True)
    b.to_csv('scalp_test.csv',index=False);df.to_csv('scalp_examples.csv',index=False)
    json.dump(summary,open('scalp_metrics.json','w'),indent=2);dump((fit(df),f),'scalp.joblib')
if __name__=='__main__':run()
