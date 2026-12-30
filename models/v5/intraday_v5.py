"""AXERA V5: fixed-time, prior+opening features. Research-only, no orders."""
from pathlib import Path
from datetime import datetime
from zoneinfo import ZoneInfo
import argparse,json,math
import numpy as np,pandas as pd
from sklearn.pipeline import make_pipeline
from sklearn.impute import SimpleImputer
from sklearn.preprocessing import StandardScaler
from sklearn.linear_model import LogisticRegression
from joblib import dump,load
from model import DATA,OUT,REG,boardmap
from intraday import load_daily,tick,up_tick,down_tick,ceil,floor
from model_v4 import wilson
Z=ZoneInfo('Asia/Makassar')
CHECKPOINTS=(610,620,635)
F=['move','gap','progress','distance_cap','range','vwap_dist','log_value','last_share','close_location','log_rvol','breakout','tick_pct','prev_ret','prev_log_value','last_return','upper_wick','relative_high','volume_accel']
PRIOR=['prior_logit','prior_disagree']
MINUTES={610:'10:10',620:'10:20',635:'10:35'}
def logit(x):
    x=np.clip(x,1e-7,1-1e-7);return np.log(x/(1-x))
def sigmoid(x):return 1/(1+np.exp(-np.clip(x,-35,35)))
def read_bars(q):
    q=q['chart']['result'][0] if 'chart' in q else q
    b=q['indicators']['quote'][0];ds={}
    for i,ts in enumerate(q['timestamp']):
        stamp=datetime.fromtimestamp(ts,Z)
        if stamp.second or stamp.minute%5:continue
        z=[b[x][i] for x in ['open','high','low','close','volume']]
        if None in z or min(z[:4])<=0 or z[4]<0 or z[1]<max(z[0],z[3]) or z[2]>min(z[0],z[3]) or z[1]<z[2]:continue
        ds.setdefault(stamp.date().isoformat(),{})[stamp.hour*60+stamp.minute]=np.array(z,dtype=float)
    return q['meta'],ds
def window_vol(r,k):
    keys=list(range(600,k,5))
    if not all(i in r for i in keys):return None
    # 10:00 candle includes auction/feed anomalies; use subsequent volume only.
    return sum(r[i][4] for i in keys[1:])
def make_features(r,k,ref,cap,prior3,prior4,prev_ret,prev_log_value,history):
    keys=list(range(600,k,5))
    if not all(i in r for i in keys):return None
    w=np.array([r[i] for i in keys]);a=w[1:];vol=a[:,4].sum();c=a[-1,3];hi=w[:,1].max();lo=w[:,2].min()
    if ref<50 or c<50 or cap<=ref or vol<=0 or a[-1,4]<=0 or hi>=cap or lo<=0:return None
    med=np.median(history[-10:]) if len(history)>=5 else np.nan
    vwap=np.average(a[:,1:4].mean(axis=1),weights=a[:,4])
    rr=vol/med if med>0 else np.nan
    # Only bars with start time < checkpoint; no current/incomplete candle.
    p=(prior3+prior4)/2.0
    return dict(move=c/a[0,0]-1,gap=w[0,0]/ref-1,progress=(c-ref)/(cap-ref),distance_cap=cap/c-1,range=hi/lo-1,vwap_dist=c/vwap-1,log_value=np.log1p((a[:,4]*a[:,3]).sum()),last_share=a[-1,4]/vol,close_location=(c-lo)/max(hi-lo,1),log_rvol=np.log1p(rr) if rr>=0 else np.nan,breakout=float(c>w[:-1,1].max()),tick_pct=tick(c)/c,prev_ret=prev_ret,prev_log_value=prev_log_value,last_return=a[-1,3]/a[-1,0]-1,upper_wick=(a[-1,1]-a[-1,3])/c,relative_high=hi/c-1,volume_accel=np.log1p(a[-1,4])-np.log1p(a[:-1,4].mean()) if len(a)>1 else 0.,prior_logit=logit(p),prior_disagree=abs(logit(prior3)-logit(prior4)),prior_p=p,signal_price=c,cap=cap,reference=ref,opening_high=hi,opening_low=lo,rvol=rr)
def paper(r,k,x):
    # Hypothetical order from next bar, not evidence of execution.
    out=dict(reason='unverified',filled=False,net=np.nan,tp_hit=0,entry=np.nan,exit=np.nan)
    if k not in r:return out
    op,h,l,cl,v=r[k];entry=up_tick(op);target=ceil(entry*1.02);sl=floor(entry*.99)
    out['entry']=entry
    if v<=0 or entry>max(x['signal_price']*1.01,up_tick(x['signal_price'])) or h<entry or target>x['cap'] or entry>=x['cap']:
        out['reason']='no_fill';return out
    # Missing post-fill candles invalidate outcome unless exit already occurred.
    for j in range(k,k+60,5):
        if j not in r:return out
        o,hi,lo,close,vol=r[j]
        if vol<=0:continue
        if lo<=sl:ex=down_tick(min(sl,o));reason='stop'
        elif hi>=target:ex=down_tick(target);reason='tp'
        elif j==k+55:ex=down_tick(close);reason='time'
        else:continue
        out.update(reason=reason,filled=True,net=ex*.9975/(entry*1.0015)-1,tp_hit=int(reason=='tp'),exit=ex);return out
    return out
def load_priors():
    a=pd.read_csv(OUT/'v3_reference'/'validation_predictions.csv',usecols=['target_date','ticker','ara_p','close','cap_next','tier']).rename(columns={'ara_p':'p3'})
    b=pd.read_csv(OUT/'v4_validation_predictions.csv',usecols=['target_date','ticker','ara_p']).rename(columns={'ara_p':'p4'})
    z=a.merge(b,on=['target_date','ticker'],validate='one_to_one')
    return z.set_index(['ticker','target_date'])
def build():
    d=load_daily();pri=load_priors();board=boardmap('board_2026-12-21.json');records=[]
    for f in sorted((DATA/'bars').glob('*.json')):
        meta,ds=read_bars(json.load(open(f)));t=meta['symbol'].split('.')[0]
        if board.get(t) not in REG:continue
        hist={k:[] for k in CHECKPOINTS}
        for day,r in sorted(ds.items()):
            if day>'2026-12-21':break
            for k in CHECKPOINTS:
                vol=window_vol(r,k);old=hist[k].copy()
                if vol is not None and vol>0:hist[k].append(vol)
                if (t,day) not in pri.index or (t,day) not in d.index:continue
                row=d.loc[(t,day)];p=pri.loc[(t,day)]
                ref=float(row.previous)
                if ref!=p.close or ref<50:continue
                x=make_features(r,k,ref,float(p.cap_next),p.p3,p.p4,row.prev_ret,row.prev_log_value,old)
                if x is None:continue
                valid=bool(row.high<=x['cap'] and row.volume>0 and x['opening_high']<=row.high and x['opening_low']>=row.low)
                x.update(day=day,checkpoint=k,ticker=t,tier=p.tier,valid=valid,ara=int(valid and row.high==x['cap']))
                x.update(paper(r,k,x));records.append(x)
    return pd.DataFrame(records).sort_values(['checkpoint','day','ticker'])
def model(t,features):
    return make_pipeline(SimpleImputer(strategy='median',add_indicator=True),StandardScaler(),LogisticRegression(C=.15,max_iter=1000)).fit(t[features],t.ara)
def adjust(p,y):
    # Intercept-only recalibration to 10 prior sessions; keep ranking intact.
    if len(y)==0 or sum(y)==0:return 0.
    l,h=-10.,10.
    for _ in range(60):
        m=(l+h)/2
        if sigmoid(logit(p)+m).mean()>y.mean():h=m
        else:l=m
    return (l+h)/2
def ranks(q,col,k):
    return q.sort_values(['day',col,'ticker'],ascending=[True,False,True]).groupby('day').head(k)
def met(q,col):
    from sklearn.metrics import roc_auc_score,average_precision_score
    v=q[q.valid];p=v[col];out={'candidates':len(q),'verified':len(v),'actual_ara':int(v.ara.sum()),'auc':float(roc_auc_score(v.ara,p)) if v.ara.nunique()>1 else None,'ap':float(average_precision_score(v.ara,p)) if v.ara.sum()>0 else None,'top':{}}
    for k in [1,3,5,10]:
        a=ranks(q,col,k);h=int((a.valid&a.ara.eq(1)).sum());n=len(a)
        out['top'][str(k)]={'picks':n,'hits':h,'precision':h/n if n else None,'days_hit':int(a.assign(hit=a.valid&a.ara.eq(1)).groupby('day').hit.any().sum()),'wilson95':wilson(h,n)}
    return out
def trade_stats(q,col):
    # Fixed tradability research criteria, no threshold tuned on test.
    q=q[q.tier.isin(['MID','LIQUID']) & q.distance_cap.ge(.05)&q.tick_pct.le(.01)&q.rvol.ge(1)]
    a=ranks(q,col,3);z=a[a.filled]
    return dict(picks=len(a),fills=len(z),no_fill=int(a.reason.eq('no_fill').sum()),unverified=int((~a.filled&~a.reason.eq('no_fill')).sum()),tp=int(z.tp_hit.sum()),mean_net=float(z.net.mean()) if len(z) else None,net_positive=int((z.net>0).sum()))
def train(df):
    dates=sorted(df.day.unique());cal_start=dates[-30];test_start=dates[-20];metrics={'dates':{'train':[dates[0],dates[-31]],'cal':[cal_start,dates[-21]],'test':[test_start,dates[-1]]},'coverage':{'symbols':int(df.ticker.nunique()),'sessions':len(dates)},'checkpoints':{}}
    models={};preds=[]
    for k in CHECKPOINTS:
        a=df[df.checkpoint.eq(k)];t=a[a.day.lt(cal_start)&a.valid];c=a[a.day.ge(cal_start)&a.day.lt(test_start)&a.valid];b=a[a.day.ge(test_start)].copy()
        mm=model(t,F+PRIOR);mi=model(t,F)
        for name,mo,fs in [('fusion',mm,F+PRIOR),('opening',mi,F)]:
            shift=adjust(mo.predict_proba(c[fs])[:,1],c.ara)
            b[name+'_p']=sigmoid(logit(mo.predict_proba(b[fs])[:,1])+shift)
            models[(k,name)]=(mo,fs,shift)
        metrics['checkpoints'][str(k)]={'train_hits':int(t.ara.sum()),'cal_hits':int(c.ara.sum()),'prior':met(b,'prior_p'),'opening':met(b,'opening_p'),'fusion':met(b,'fusion_p'),'paper_prior':trade_stats(b,'prior_p'),'paper_fusion':trade_stats(b,'fusion_p')}
        if k==620:
            prev=pd.read_csv(OUT/'v3_reference'/'intraday_test.csv',usecols=['day','ticker','p_ara_after_1020','ara_valid','ara']).rename(columns={'ara':'old_ara','ara_valid':'old_valid'})
            same=b.merge(prev,on=['day','ticker'],validate='one_to_one');same['valid']=same.valid&same.old_valid&same.ara.eq(same.old_ara)
            metrics['same_1020_v3']={'v3':met(same,'p_ara_after_1020'),'v5':met(same,'fusion_p'),'daily_prior':met(same,'prior_p')}
        preds.append(b);print(k, 'hits',metrics['checkpoints'][str(k)]['fusion']['top'],flush=True)
    # Descriptive same-universe risk subset, no tuning on test.
    result=pd.concat(preds);metrics['headroom_5pct_mid_liquid']={}
    for k,g in result.groupby('checkpoint'):
        q=g[g.distance_cap.ge(.05)&g.tier.isin(['MID','LIQUID'])]
        metrics['headroom_5pct_mid_liquid'][str(k)]={c:met(q,c+'_p') for c in ['prior','opening','fusion']}
    metrics['execution_status']='RESEARCH_ONLY_ALL_PAPER_NET_NEGATIVE' if all(x['paper_fusion']['mean_net'] is not None and x['paper_fusion']['mean_net']<=0 for x in metrics['checkpoints'].values()) else 'RESEARCH_ONLY_UNVALIDATED'
    metrics['prospective_status']='NO_PROSPECTIVE_RESULT_YET'
    # No post-test tuning/refit. Hold model fixed before 29 Dec observations.
    return models,metrics,result
def main():
    d=build();print('rows',len(d),'symbols',d.ticker.nunique(),flush=True)
    models,metrics,pr=train(d)
    dump({'models':models,'checkpoint_minutes':CHECKPOINTS,'training_dates':metrics['dates'],'scope':'WATCH only'},OUT/'intraday_v5.joblib',compress=3)
    (OUT/'intraday_v5_metrics.json').write_text(json.dumps(metrics,indent=2))
    pr.to_csv(OUT/'intraday_v5_test.csv',index=False)
    print('same 1020',metrics['same_1020_v3'],flush=True)
if __name__=='__main__':main()
