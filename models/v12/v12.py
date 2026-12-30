from daily import *
import json
from sklearn.isotonic import IsotonicRegression
from threadpoolctl import threadpool_limits
TARGET=['up3','up5','up10','up15','ara','down3']
EXTRA=['z_volume','z_frequency','anomaly']
KR=['kret','khigh','available']
def dataset():
    d=pd.read_csv(I/'daily.csv.gz').sort_values(['ticker','date'])
    top=pd.read_csv(I/'top10.csv')
    x=features(top,d)
    for c in ['volume','frequency']:
        a=np.log1p(d[c])
        roll=a.groupby(d.ticker).transform(lambda s:s.shift().rolling(20,min_periods=10).mean())
        sd=a.groupby(d.ticker).transform(lambda s:s.shift().rolling(20,min_periods=10).std())
        d['z_'+c]=((a-roll)/sd.replace(0,np.nan)).clip(-6,6)
    x=x.merge(d[['date','ticker']+EXTRA[:2]],on=['date','ticker'],validate='1:1')
    x['anomaly']=(x.z_volume.ge(2)&x.z_frequency.ge(2)).astype(int)
    x=x.merge(pd.read_csv(I/'kronos.csv'),how='left',on=['target_date','ticker'],validate='1:1')
    x['available']=x.kret.notna().astype(int)
    q=d[['date','ticker','previous','high','low','close','volume']].rename(columns={'date':'target_date',**{k:'y_'+k for k in ['previous','high','low','close','volume']}})
    x=x.merge(q,on=['target_date','ticker'],how='left',validate='1:1')
    x['valid']=x.y_previous.eq(x.close)&x.y_volume.gt(0)&x.y_close.between(x.y_low,x.y_high)&x.y_low.gt(0)
    for n in [3,5,10,15]:x['up'+str(n)]=(x.y_high*100>=x.close*(100+n)).astype(int)
    x['down3']=(x.y_low*100<=x.close*97).astype(int)
    x['ara']=x.hit
    x['clean5']=(x.up5.eq(1)&x.down3.eq(0)).astype(int)
    assert (x.date<x.target_date).all() and x.groupby('target_date').size().eq(10).all()
    return x.sort_values(['target_date','ticker']).reset_index(drop=True)
def usable(x,t):
    return x.reason.eq('ok') if t=='ara' else x.valid
def predict(t,q,fs):
    assert t.target_date.max()<=q.date.min() and t.target_date.nunique()>=20
    res=[]
    for label in TARGET:
        z=t[usable(t,label)]
        if z[label].nunique()<2:
            res.append(np.full(len(q),(z[label].sum()+1)/(len(z)+2)));continue
        m=make_pipeline(SimpleImputer(strategy='median',keep_empty_features=True),StandardScaler(),LogisticRegression(C=.05,max_iter=300))
        res.append(m.fit(z[fs],z[label]).predict_proba(q[fs])[:,1])
    p=np.column_stack(res)
    p[:,:5]=np.minimum.accumulate(p[:,:5],axis=1)
    return p
def backtest(x):
    out=[]
    for i,(dt,q) in enumerate(x.groupby('target_date')):
        if i<20:continue
        q=q.copy()
        t=x[x.target_date<dt]
        for name,fs in [('base',F),('anom',F+EXTRA),('full',F+EXTRA+KR)]:
            q[[name+'_'+k for k in TARGET]]=predict(t,q,fs)
        q['utility']=q.full_up5-.6*q.full_down3
        q['threshold']=np.where(q.breadth<.35,.25,np.where(q.breadth>.50,.15,.20))
        q['rank_risk']=q.utility.rank(method='first',ascending=False)
        q['selected']=q.rank_risk.le(3)&q.utility.ge(q.threshold)&~q.risk
        out.append(q)
    return pd.concat(out)
if __name__=='__main__':
    with threadpool_limits(1):
        d=backtest(dataset());d.to_csv(R/'predictions.csv',index=False)
        print(len(d),d.available.sum())
