"""Run from package root. Run with --score to apply the saved production models."""
import sys, json, os, glob
import numpy as np, pandas as pd
from joblib import load,dump
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import roc_auc_score, average_precision_score, brier_score_loss
from ara_model import load_rows,features,limit,score,top_metrics
from lightgbm import LGBMClassifier
from catboost import CatBoostClassifier
def raw(ms,X):
    return np.mean([m.predict_proba(X)[:,1] for m in ms],axis=0)
def logits(p):
    q=np.clip(p,1e-6,1-1e-6)
    return np.log(q/(1-q)).reshape(-1,1)
def predict(b,X):
    return b[1].predict_proba(logits(raw(b[0],X)))[:,1]
def fit(t,c,y):
    ms=[LGBMClassifier(n_estimators=90,num_leaves=13,learning_rate=.07,min_child_samples=160,reg_lambda=6,n_jobs=3,random_state=42,verbosity=-1,max_bin=63),
        CatBoostClassifier(iterations=95,depth=5,learning_rate=.09,l2_leaf_reg=6,thread_count=3,random_seed=42,verbose=False,allow_writing_files=False,border_count=64)]
    for m in ms:m.fit(t[F],t[y])
    lr=LogisticRegression(C=5).fit(logits(raw(ms,c[F])),c[y])
    return ms,lr
def report(z,y,col):
    u=z.copy();u['label']=z[y];p=z[col]
    return dict(n=len(z),hits=int(z[y].sum()),auc=roc_auc_score(z[y],p),ap=average_precision_score(z[y],p),brier=None if col=="ret1" else brier_score_loss(z[y],p),top=top_metrics(u,p.to_numpy()))
if __name__=='__main__':
    paths=sorted(glob.glob('daily/*.json'));dates=[os.path.basename(p)[:10] for p in paths]
    assert dates==json.load(open('sessions.json')),'Check completeness against sessions.json'
    scoring='--score' in sys.argv
    print('input',len(paths),flush=True)
    a,_=load_rows('daily','board_snapshot.json')
    assert not a.duplicated(['ticker','date']).any()
    a,base=features(a)
    a['tradesize']=np.log1p(a.value/a.frequency.clip(lower=1))
    a['shadow']=a.day_high_ret-a.ret1
    a['near_cap']=a.ara_limit/a.close-1
    a['reversal']=a.ret1-a.lag1_ret
    extra=['tradesize','shadow','near_cap','reversal']
    for k in ['ret1','volume_rel20','volatility20','log_value','mom5']:
        a[k+'_rank']=a.groupby('date')[k].rank(pct=True)
        extra.append(k+'_rank')
    F=base+extra
    a[F]=a[F].replace([np.inf,-np.inf],np.nan)
    now=a[a.eligible&(a.date==dates[-1])].copy()
    z=a[a.eligible&a.valid_label].copy()
    del a
    z['ara']=z.label
    for n in (5,10):z['up'+str(n)]=((z.next_high*100>=z.close*(100+n))&(z.next_volume>0)).astype(int)
    tasks=['ara','up5','up10']
    if not scoring:
        v1=load('model.joblib')
        sets=[]
        for j in [60,40,20,0]:
            t=z[z.next_date<=dates[-j-61]]
            c=z[(z.next_date>dates[-j-61])&(z.next_date<=dates[-j-1])]
            s=z[(z.next_date>dates[-j-1])&(z.next_date<=dates[19-j])].copy() if j else now
            print('fold',j,len(t),len(c),len(s),flush=True)
            if j:
                s['v1']=score(v1['model'],v1['calibrator'],s[base])
                s['fold']=j
            for y in tasks:
                if j in [40,20] and y!='ara':
                    b=fixed[y]
                else:
                    b=fit(t,c,y)
                    if j==60:
                        if y=='ara':fixed={}
                        fixed[y]=b
                if j:
                    s[y+'_p']=predict(b,s[F])
                    if y=='ara':s['frozen']=predict(fixed[y],s[F])
                else:dump((b,F,dates[-1]),y+'.joblib',compress=3)
            if j:sets.append(s)
        e=pd.concat(sets)
        out={k:report(e,'ara',k) for k in ['v1','frozen','ara_p','ret1']}
        for y in tasks[1:]:out[y]=report(e,y,y+'_p')
        out['folds']=[dict(start=str(q.next_date.min().date()),end=str(q.next_date.max().date()),**{k:report(q,'ara',k)['top'] for k in ['v1','ara_p']}) for _,q in e.groupby('fold',sort=False)]
        out['bins']=[dict(n=len(q),predicted=q.ara_p.mean(),observed=q.ara.mean()) for _,q in e.groupby(pd.cut(e.ara_p,[0,.01,.025,.05,.1,.2,1]),observed=True)]
        json.dump(out,open('evaluation.json','w'),indent=2)
        e[['next_date','ticker','close','ara','up5','up10','ara_p','up5_p','up10_p','frozen','v1','ret1','fold']].to_csv('oos.csv',index=False)
        print('comparison',[(k,out[k]['top']['10']) for k in ['v1','frozen','ara_p']],flush=True)
    for y in tasks:
        b,cols,end=load(y+'.joblib');assert F==cols and end<=dates[-1]
        now[y+'_p']=predict(b,now[F])
    now['cap']=limit(now.close.to_numpy())
    now['similar_count']=0
    # empirical nearest historical neighbours, same ARA band
    from sklearn.preprocessing import RobustScaler
    factors=['ret1','mom5','volatility20','volume_rel20_rank','clv','market_breadth','ara_count5','log_value']
    from sklearn.neighbors import NearestNeighbors
    for i,g in now.groupby(pd.cut(now.close,[0,200,5000,np.inf]),observed=True):
        h=z[(z.close>i.left)&(z.close<=i.right)].dropna(subset=factors)
        valid=g.dropna(subset=factors)
        if len(h)<100 or valid.empty:continue
        sc=RobustScaler().fit(h[factors])
        ids=NearestNeighbors(n_neighbors=100,algorithm='kd_tree').fit(sc.transform(h[factors])).kneighbors(sc.transform(valid[factors]),return_distance=False)
        now.loc[valid.index,'similar_count']=100
        now.loc[valid.index,'similar_ara_rate']=h.ara.to_numpy()[ids].mean(axis=1)
    now=now.sort_values('ara_p',ascending=False)
    now[['date','ticker','close','cap','ara_p','up5_p','up10_p','ret1','volume_rel20','value','similar_count','similar_ara_rate']].to_csv('today.csv',index=False)
    print(now[['ticker','ara_p','up5_p','up10_p']].head(10),flush=True)
