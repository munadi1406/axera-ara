from engine import *
from sklearn.ensemble import HistGradientBoostingClassifier, HistGradientBoostingRegressor
from sklearn.metrics import brier_score_loss,average_precision_score
from threadpoolctl import threadpool_limits
import joblib
F='k prevret prevvalue gap move room fade location turn lastvol lastret wide step'.split()
def fit(t,start):
    assert t.day.max()<start
    out={}
    for label in ['pull','win','fill','ev']:
        z=t[t[label].notna()]
        cls=HistGradientBoostingRegressor if label=='ev' else HistGradientBoostingClassifier
        m=cls(max_iter=55,learning_rate=.06,max_leaf_nodes=10,min_samples_leaf=70,l2_regularization=5,early_stopping=False,random_state=13)
        m.fit(z[F],z[label])
        out[label]=m
    return out
def predict(models,q):
    p=q.copy()
    for n,m in models.items():p['p_'+n]=m.predict(p[F]) if n=='ev' else m.predict_proba(p[F])[:,1]
    return p
def run():
    d=pd.read_csv(R/'panel.csv.gz')
    d['win']=d.outcome.eq('tp').astype(float).where(d.entry.notna()&d.net.notna())
    d['fill']=d.entry.notna().astype(float).where(d.outcome!='missing')
    d['ev']=d.net.fillna(-.03)
    dates=sorted(pd.read_csv(I/'daily.csv.gz').day.unique())[-40:]
    rows=[];quality=[]
    for j in range(0,40,10):
        start=dates[j]
        t=d[d.day<start];q=d[d.day.isin(dates[j:j+10])]
        print(start,len(t),len(q),flush=True)
        models=fit(t,start)
        joblib.dump(models,R/f'model_{start}.joblib')
        p=predict(models,q)
        p['block']=j//10+1
        for name in ['pull','win','fill']:
            z=p[p[name].notna()]
            quality.append([start,name,len(z),z[name].mean(),z['p_'+name].mean(),brier_score_loss(z[name],z['p_'+name]),brier_score_loss(z[name],np.full(len(z),t[name].mean())),average_precision_score(z[name],z['p_'+name])])
        rows.append(p)
    pd.DataFrame(quality,columns='start target n observed predicted brier baseline_brier AP'.split()).to_csv(R/'quality.csv',index=False)
    x=pd.concat(rows)
    x['gap_alert']=x.gap.ge(.05)
    x['watch']=(x.p_ev>0)&(x.p_fill>=.25)&(x.p_pull<.50)&~x.gap_alert&(x.room>=.06)
    x.to_csv(R/'oos.csv.gz',index=False,compression={'method':'gzip','compresslevel':1})
    x[x.v12].sort_values(['day','ticker','k']).to_csv(R/'V12-detail.csv',index=False)
if __name__=='__main__':
    with threadpool_limits(2):run()
