"""Research opening-window reranker; independent of daily model, no orders."""
from pathlib import Path
from datetime import datetime
from zoneinfo import ZoneInfo
import json, math
import numpy as np, pandas as pd
from sklearn.pipeline import make_pipeline
from sklearn.impute import SimpleImputer
from sklearn.preprocessing import StandardScaler
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import roc_auc_score,average_precision_score
from joblib import dump
from model import DATA,OUT,REG,boardmap,COLS,cap,evaluate
Z=ZoneInfo('Asia/Makassar');F=['move','gap','range','vwap_dist','log_value','last_volume_share','close_location','rvol','orb_break','distance_cap','tick_pct','prev_ret','prev_log_value']
def tick(p):return 1 if p<200 else 2 if p<500 else 5 if p<2000 else 10 if p<5000 else 25
def up_tick(p):return p+tick(p)
def down_tick(p):return max(1,p-tick(p-1e-6))
def ceil(p):return math.ceil((p-1e-8)/tick(p))*tick(p)
def floor(p):return math.floor((p+1e-8)/tick(p))*tick(p)
def load_daily():
    # Labels ONLY. Previous close/current reference for historical features known pre-open.
    dates=sorted((DATA/'daily').glob('*.json'))[-80:]
    frames=[]
    for f in dates:
        a=pd.DataFrame(json.load(open(f)),columns=COLS);a['day']=f.stem;frames.append(a)
    d=pd.concat(frames,ignore_index=True).sort_values(['ticker','day']).reset_index(drop=True)
    d['prev_ret']=(d.close/d.previous-1).groupby(d.ticker).shift(1)
    d['prev_log_value']=np.log1p(d.groupby('ticker').value.shift(1))
    return d.set_index(['ticker','day'])
def build():
    d=load_daily();boards=boardmap('board_2026-12-21.json');records=[]
    for f in sorted((DATA/'bars').glob('*.json')):
        q=json.load(open(f));t=q['meta']['symbol'].split('.')[0]
        if boards.get(t) not in REG:continue
        bars=q['indicators']['quote'][0]; ds={}
        for i,ts in enumerate(q['timestamp']):
            stamp=datetime.fromtimestamp(ts,Z);k=stamp.hour*60+stamp.minute
            if stamp.second or stamp.minute%5:continue
            z=[bars[x][i] for x in ['open','high','low','close','volume']]
            if None in z or min(z[:4])<=0 or z[4]<0 or z[1]<max(z[0],z[3]) or z[2]>min(z[0],z[3]):continue
            ds.setdefault(stamp.date().isoformat(),{})[k]=np.array(z,dtype=float)
        hist=[]
        for day,r in sorted(ds.items()):
            if day>'2026-12-21' or (t,day) not in d.index:continue
            row=d.loc[(t,day)];ref=float(row.previous);ceiling=float(cap(ref))
            if ref<50 or not all(k in r for k in [600,605,610,615]):continue
            a=np.array([r[k] for k in [605,610,615]])
            vol=a[:,4].sum()
            if vol<=0 or a[-1,4]<=0:continue
            prev_median=np.median(hist[-10:]) if len(hist)>=5 else np.nan
            hist.append(vol)
            # No current day's high/close/volume used as inputs.
            c=a[-1,3];hi=max(a[:,1]);lo=min(a[:,2]);vwap=np.average(a[:,1:4].mean(axis=1),weights=a[:,4])
            if max(r[600][1],hi)>=ceiling or c<50:continue
            x=dict(day=day,ticker=t,move=c/a[0,0]-1,gap=a[0,0]/ref-1,range=hi/lo-1,vwap_dist=c/vwap-1,log_value=np.log1p((a[:,4]*a[:,3]).sum()),last_volume_share=a[-1,4]/vol,close_location=(c-lo)/max(hi-lo,1),rvol=vol/prev_median if prev_median>0 else np.nan,orb_break=float(c>max(r[600][1],a[:2,1].max())),distance_cap=ceiling/c-1,tick_pct=tick(c)/c,prev_ret=row.prev_ret,prev_log_value=row.prev_log_value)
            # ARA outcome from full disk summary, only if opening prices align and no prior hit.
            x['ara_valid']=bool(row.previous==ref and row.high<=ceiling and row.volume>0 and max(r[600][1],hi)<=row.high and min(r[600][2],lo)>=row.low)
            x['ara']=int(x['ara_valid'] and row.high==ceiling)
            x.update(reason='unverified',net=np.nan,tp_hit=0,filled=False,entry=np.nan,exit=np.nan)
            # Select candidates before knowing future data. Mark unknown/no-fill, never silently remove.
            if all(k in r for k in range(620,680,5)):
                seq=[r[k] for k in range(620,680,5)];entry=up_tick(seq[0][0]);target=ceil(entry*1.02);sl=floor(entry*.99)
                x['entry']=entry
                if seq[0][4]<=0 or seq[0][1]<entry or target>ceiling:
                    x['reason']='no_fill'
                else:
                    final=None;reason='time'
                    for op,h,l,cl,v in seq:
                        if v<=0:continue
                        if l<=sl:final=min(sl,op);reason='stop';break
                        if h>=target:final=target;reason='tp';break
                    if final is None:
                        if seq[-1][4]>0:final=seq[-1][3]
                        else:reason='stale_exit'
                    if final is not None:
                        ex=down_tick(final);x.update(filled=True,reason=reason,exit=ex,net=ex*.9975/(entry*1.0015)-1,tp_hit=int(reason=='tp'))
                    else:x['reason']=reason
            records.append(x)
    return pd.DataFrame(records).sort_values(['day','ticker'])
def model(a,y):
    return make_pipeline(SimpleImputer(strategy='median',add_indicator=True),StandardScaler(),LogisticRegression(C=.25,max_iter=1000)).fit(a[F],a[y])
def select(a,p,k=3,threshold=0):
    return a[a[p]>=threshold].sort_values(['day',p,'ticker'],ascending=[True,False,True]).groupby('day').head(k)
def stats(a):
    n=len(a); f=a[a.filled];return {'selected':n,'verified_fills':len(f),'no_fill':int(a.reason.eq('no_fill').sum()),'unverified':int((~a.filled & ~a.reason.eq('no_fill')).sum()),'tp':int(f.tp_hit.sum()),'net_positive':int((f.net>0).sum()),'mean_net':float(f.net.mean()) if len(f) else None,'days':int(a.day.nunique())}
def main():
    OUT.mkdir(exist_ok=True)
    df=build();dates=sorted(df.day.unique());assert len(dates)>=40
    a=df[df.day<dates[-30]].copy();c=df[(df.day>=dates[-30])&(df.day<dates[-20])].copy();b=df[df.day>=dates[-20]].copy()
    m=model(a[a.filled],'tp_hit')
    c['p_tp']=m.predict_proba(c[F])[:,1];b['p_tp']=m.predict_proba(b[F])[:,1]
    thresholds=[0,.05,.10,.15,.20,.25,.30,.40,.50]
    trials=[(t,stats(select(c,'p_tp',threshold=t))) for t in thresholds]
    possible=[(t,s) for t,s in trials if s['verified_fills']>=15 and (s['mean_net'] or -1)>0]
    chosen=max(possible,key=lambda x:x[1]['mean_net'])[0] if possible else None
    result={'symbols':int(df.ticker.nunique()),'sessions':len(dates),'train_dates':[dates[0],dates[-31]],'cal_dates':[dates[-30],dates[-21]],'test_dates':[dates[-20],dates[-1]],'signal_candidates':len(df),'test_all':stats(b),'top3':stats(select(b,'p_tp')),'momentum_top3':stats(select(b,'move',threshold=-1)),'calibration_threshold_trials':trials,'selected_threshold':chosen,'gated_test':stats(select(b,'p_tp',threshold=chosen)) if chosen is not None else {'selected':0,'status':'ABSTAIN_NO_POSITIVE_CALIBRATION'},'auc_tp_fills':float(roc_auc_score(b[b.filled].tp_hit,b[b.filled].p_tp))}
    va=a[a.ara_valid];vb=b[b.ara_valid]
    if va.ara.sum()>=30 and vb.ara.sum()>=5:
        ma=model(va,'ara');b['p_ara_after_1020']=ma.predict_proba(b[F])[:,1]
        vv=b.copy();vv['target_date']=pd.to_datetime(vv.day);vv['valid']=vv.ara_valid
        result['ara_after_open']=evaluate(vv,'ara','p_ara_after_1020')
        dump((ma,F,dates[-31]),OUT/'intraday_ara_experimental.joblib')
    else:result['ara_after_open']={'status':'INSUFFICIENT_POSITIVES','train_hits':int(va.ara.sum()),'test_hits':int(vb.ara.sum())}
    # Expose experimental model only; live signal disabled when validation gate fails.
    result['status']='RESEARCH_ONLY' if chosen is None or (result['gated_test'].get('mean_net') or -1)<=0 else 'PAPER_TEST_ONLY'
    dump((m,F,chosen,dates[-31]),OUT/'intraday_tp_experimental.joblib')
    b.to_csv(OUT/'intraday_test.csv',index=False)
    json.dump(result,open(OUT/'intraday_metrics.json','w'),indent=2);print(json.dumps(result,indent=2))
if __name__=='__main__':main()
