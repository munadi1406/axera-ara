"""V7 isolated research. Daily + intraday targets, delayed execution simulations.
No broker or live trade calls. V4/V5 ARA champions unchanged.
"""
import json, argparse, hashlib
from pathlib import Path
import numpy as np, pandas as pd
from sklearn.ensemble import HistGradientBoostingClassifier,HistGradientBoostingRegressor
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import average_precision_score,roc_auc_score,brier_score_loss
from joblib import dump,load
from threadpoolctl import threadpool_limits
from model import DATA, OUT, get_data, feature, attach_labels, boardmap, fit_task, cal_x, evaluate, CUTOFF, REG, cap, tick
from intraday import up_tick,down_tick,ceil,floor,load_daily
from intraday_v5 import read_bars, make_features,load_priors,window_vol,F,PRIOR,CHECKPOINTS,ranks,met
from model_v6 import v5_pred
ROOT=Path(__file__).resolve().parent
NEW=ROOT/'output_v7'; NEW.mkdir(exist_ok=True)
SEED=42
LEVELS=(5,10,15,20)
DAILY_TARGETS=[f'hit{x}' for x in LEVELS]+[f'close{x}' for x in LEVELS]+['trap']
F7=F+PRIOR+['rvol','cost_floor']
# Model is evaluated retrospectively on the same explored data windows as V3/V5/V6.
def daily_data():
    raw,dates=get_data();a,fs=feature(raw,boardmap('board_2026-12-21.json'))
    a=attach_labels(a,dates);a['next_close']=a.groupby('ticker',sort=False).close.shift(-1)
    a['valid'] &= (a.next_volume.eq(0)|(a.next_close.gt(0)&a.next_close.le(a.next_high)))
    for x in LEVELS:
        a[f'hit{x}']=((a.next_high*100>=a.close*(100+x))&(a.next_volume>0)).astype('int8')
        a[f'close{x}']=((a.next_close*100>=a.close*(100+x))&(a.next_volume>0)).astype('int8')
    a['trap']=(a.hit5.eq(1)&a.next_close.le(a.close*1.01)).astype('int8')
    return a,fs,dates

def fit_classifier(t,c,fs,y,iterations=45):
    m=HistGradientBoostingClassifier(max_iter=iterations,learning_rate=.09,max_leaf_nodes=19,min_samples_leaf=100,l2_regularization=5,early_stopping=False,random_state=SEED,max_bins=63).fit(t[fs],t[y])
    # Natural-rate logistic calibration, using ONLY the calibration partition.
    def raw(q):
        p=np.clip(m.predict_proba(q[fs])[:,1],1e-7,1-1e-7)
        return np.log(p/(1-p)).reshape(-1,1)
    cal=LogisticRegression(C=1,max_iter=500).fit(raw(c),c[y]) if c[y].nunique()==2 else None
    return m,cal

def prob(bundle,q,fs):
    m,cal=bundle;p=np.clip(m.predict_proba(q[fs])[:,1],1e-7,1-1e-7)
    return cal.predict_proba(np.log(p/(1-p)).reshape(-1,1))[:,1] if cal else p

def monotone(q):
    for prefix in ['hit','close']:
        cols=[f'{prefix}{x}_p' for x in LEVELS]
        q[cols]=np.minimum.accumulate(q[cols].to_numpy(),axis=1)
    for x in LEVELS:q[f'close{x}_p']=np.minimum(q[f'close{x}_p'],q[f'hit{x}_p'])
    # A target beyond the estimated exchange cap is mechanically impossible.
    if {'cap_next','close'}.issubset(q.columns):
        for x in LEVELS:
            impossible=q.cap_next*100<q.close*(100+x)
            q.loc[impossible,[f'hit{x}_p',f'close{x}_p']]=0.
    q['trap_p']=np.minimum(q.trap_p,q.hit5_p)
    return q

def daily_train():
    a,fs,dates=daily_data()
    dates=[x for x in dates if x<=CUTOFF]; ca,te=dates[-120],dates[-60]
    q=a[a.eligible&a.target_date.notna()&a.target_date.le(CUTOFF)].copy()
    t=q[q.valid&q.target_date.lt(ca)];c=q[q.valid&q.target_date.ge(ca)&q.target_date.lt(te)];b=q[q.target_date.ge(te)].copy()
    print('daily',len(t),len(c),len(b),'dates',ca,te,flush=True)
    models={}
    for y in DAILY_TARGETS:
        print('fit',y,flush=True);models[y]=fit_classifier(t,c,fs,y);b[y+'_p']=prob(models[y],b,fs)
    b=monotone(b)
    v3=pd.read_csv(OUT/'v3_reference'/'validation_predictions.csv',parse_dates=['target_date'])
    v4=pd.read_csv(OUT/'v4_validation_predictions.csv',parse_dates=['target_date'])
    v3=v3[['target_date','ticker','up5_p','up10_p','up15_p','ara_p']].rename(columns={'ara_p':'v3_ara_p',**{f'up{x}_p':f'v3_hit{x}_p' for x in [5,10,15]}})
    b=b.merge(v3,on=['target_date','ticker'],validate='one_to_one').merge(v4[['target_date','ticker','ara_p']].rename(columns={'ara_p':'v4_ara_p'}),on=['target_date','ticker'],validate='one_to_one')
    metrics={'dates':{'train':[str(t.target_date.min().date()),str(t.target_date.max().date())],'cal':[str(c.target_date.min().date()),str(c.target_date.max().date())],'test':[str(b.target_date.min().date()),str(b.target_date.max().date())]},'rows':[len(t),len(c),len(b)],'sessions_total':len(a.date.unique()),'test_symbols':int(b.ticker.nunique()),'metrics':{},'baseline':{},'warning':'Retrospective repeated window. Board snapshot and cap history are approximate, not point-in-time membership.'}
    for y in DAILY_TARGETS:
        metrics['metrics'][y]=evaluate(b,y)
    for x in [5,10,15]:metrics['baseline'][f'hit{x}']=evaluate(b,f'hit{x}',f'v3_hit{x}_p')
    metrics['champion_ara_v4']=evaluate(b,'ara','v4_ara_p')
    cols=['target_date','ticker','tier','close','cap_next','valid','ara','v4_ara_p','v3_ara_p']+DAILY_TARGETS+[y+'_p' for y in DAILY_TARGETS]+[f'v3_hit{x}_p' for x in [5,10,15]]
    b[cols].to_csv(NEW/'daily_test.csv.gz',index=False,compression='gzip')
    # Historical newest available close; no claim of real-time or next-day session status.
    current=boardmap('board_2026-12-28.json'); old=boardmap('board_2026-12-21.json')
    latest_raw=a[a.date.eq(a.date.max())].copy()
    frozen_scores=pd.read_csv(OUT/'screen_v4_latest.csv')
    print('screen columns',frozen_scores.columns.tolist(),flush=True)
    scored=latest_raw[latest_raw.eligible & latest_raw.ticker.map(current).eq(latest_raw.ticker.map(old))].copy()
    for y in DAILY_TARGETS:scored[y+'_p']=prob(models[y],scored,fs)
    scored=monotone(scored)
    screen=scored[['ticker','date','close','tier','cap_next']+[y+'_p' for y in DAILY_TARGETS]]
    inventory=pd.DataFrame({'ticker':list(current),'board':list(current.values())})
    screen=inventory.merge(screen,on='ticker',how='outer')
    screen=screen.merge(frozen_scores[['ticker','v4_ara_p','rank_v4']],on='ticker',how='left',validate='one_to_one')
    screen['status']=np.where(screen.hit5_p.notna(),'WATCH_EXPERIMENTAL','WAIT_NOT_SCORED')
    screen.to_csv(NEW/'historical_daily_screen.csv',index=False)
    metrics['inventory']={'tickers':len(screen),'scored':int(screen.hit5_p.notna().sum()),'as_of':str(a.date.max().date())}
    dump({'models':models,'features':fs,'scope':'EXPERIMENTAL','execution_enabled':False,'dates':metrics['dates']},NEW/'daily_v7.joblib',compress=3)
    (NEW/'daily_metrics.json').write_text(json.dumps(metrics,indent=2))
    print('DAILY done',[(y,round(metrics['metrics'][y]['top']['3']['precision_conservative'],3)) for y in DAILY_TARGETS],flush=True)

def simulate(r,k,x,lag=10,extra_tick=0,buy_fee=.0015,sell_fee=.0025):
    """Decision at k+lag, entry no earlier than following completed-slot opening.
    Model fill proxy. 1 lot minimal modeled bar participation; no queue or depth.
    """
    start=k+lag+5
    base=dict(reason='unverified',filled=False,net=np.nan,entry=np.nan,exit=np.nan,stop=np.nan,target=np.nan,entry_minute=start)
    if start not in r:return base
    op,h,l,c,v=r[start];entry=up_tick(op)
    if extra_tick:entry=up_tick(entry)
    base['entry']=entry;target=ceil(entry*1.03);stop=floor(entry*.98)
    base.update(stop=stop,target=target)
    # Relative limit from data actually observed. At 1 tick minimum to avoid rounding artifact.
    if v<100 or h<entry or entry>max(x['signal_price']*1.01,up_tick(x['signal_price'])) or target>x['cap'] or entry>=x['cap']:
        base['reason']='no_fill';base['net']=0.;return base
    # Intrabar SL/TP ambiguity: stop first; if market gaps below stop, exit worse.
    for j in range(start,start+30,5):
        if j not in r:return base
        o,hi,lo,close,vol=r[j]
        if vol<100:continue
        if lo<=stop: ex=down_tick(min(stop,o));reason='stop'
        elif hi>=target:ex=down_tick(target);reason='tp'
        elif j==start+25:ex=down_tick(close);reason='time'
        else:continue
        if extra_tick:ex=down_tick(ex)
        # Price below observed low after slippage is a conservative synthetic stress, not claimed fill.
        return dict(base,reason=reason,filled=True,exit=ex,net=ex*(1-sell_fee)/(entry*(1+buy_fee))-1)
    return base

def eligible(q):
    return q.tier.isin(['MID','LIQUID']) & q.distance_cap.ge(.05) & q.tick_pct.le(.01)&q.rvol.ge(1) & q.vwap_dist.ge(0)

def build_intraday():
    d=load_daily();pri=load_priors();boards=boardmap('board_2026-12-21.json');records=[]
    for f in sorted((DATA/'bars').glob('*.json')):
        meta,ds=read_bars(json.load(open(f)));t=meta['symbol'].split('.')[0]
        if boards.get(t) not in REG:continue
        hist={k:[] for k in CHECKPOINTS}
        for day,r in sorted(ds.items()):
            if day>'2026-12-21':break
            for k in CHECKPOINTS:
                vol=window_vol(r,k);old=hist[k].copy()
                if vol is not None and vol>0:hist[k].append(vol)
                if (t,day) not in pri.index or (t,day) not in d.index:continue
                row=d.loc[(t,day)];p=pri.loc[(t,day)];ref=float(row.previous)
                if ref!=p.close or ref<50:continue
                x=make_features(r,k,ref,float(p.cap_next),p.p3,p.p4,row.prev_ret,row.prev_log_value,old)
                if x is None:continue
                valid=bool(row.high<=x['cap'] and row.volume>0 and x['opening_high']<=row.high and x['opening_low']>=row.low)
                x.update(day=day,checkpoint=k,ticker=t,tier=p.tier,valid=valid,ara=int(valid and row.high==x['cap']),cost_floor=.004+2*x['tick_pct'])
                x.update(simulate(r,k,x))
                stress=simulate(r,k,x,lag=15,extra_tick=1,buy_fee=.0025,sell_fee=.0035)
                x['stress_net']=stress['net'];x['stress_reason']=stress['reason']
                x['positive']=int(x['filled'] and x['net']>0)
                # Stop/negative filled outcome; distinct from no-fill.
                x['bad_fill']=int(x['filled'] and x['net']<=0)
                records.append(x)
    q=pd.DataFrame(records).sort_values(['checkpoint','day','ticker'])
    q[F7]=q[F7].replace([np.inf,-np.inf],np.nan)
    return q

def stats(q,col,threshold=None):
    e=q[eligible(q)];e=e if threshold is None else e[e[col]>threshold]
    s=ranks(e,col,3).copy()
    # Do not quietly remove a chosen candidate when exchange/price validation failed.
    s.loc[~s.valid,['net','stress_net']]=np.nan
    s.loc[~s.valid,'filled']=False
    s.loc[~s.valid,'reason']='unverified'
    f=s[s.filled];n=len(s);known=s.net.notna()
    return {'picks':n,'days':int(s.day.nunique()),'filled':len(f),'no_fill':int(s.reason.eq('no_fill').sum()),'unknown':int((~known).sum()),'positive':int(f.net.gt(0).sum()),'stops':int(f.reason.eq('stop').sum()),'net_fill':float(f.net.mean()) if len(f) else None,'net_pick':float(s.net.fillna(-.03).mean()) if n else None,'stress_net_pick':float(s.stress_net.fillna(-.03).mean()) if n else None}

def fit_intraday(t,c):
    t=t[eligible(t)&t.valid&t.net.notna()].copy()
    c=c[eligible(c)&c.valid&c.net.notna()].copy()
    t['fill_label']=t.filled.astype(int);c['fill_label']=c.filled.astype(int)
    # Separate fill / gain / loss, then expected value per attempted entry.
    out={y:fit_classifier(t,c,F7,y,iterations=30) for y in ['fill_label','positive','bad_fill']}
    ev=HistGradientBoostingRegressor(max_iter=45,learning_rate=.07,max_leaf_nodes=11,min_samples_leaf=35,l2_regularization=8,early_stopping=False,random_state=SEED).fit(t[F7],t.net.clip(-.2,.1))
    return {'classifiers':out,'ev':ev,'train':len(t),'cal':len(c),'train_fills':int(t.filled.sum()),'cal_fills':int(c.filled.sum())}
def pred_intraday(bundle,q):
    q=q.copy()
    for y,m in bundle['classifiers'].items():q[y+'_p']=prob(m,q,F7)
    q['positive_p']=np.minimum(q.positive_p,q.fill_label_p)
    q['bad_fill_p']=np.minimum(q.bad_fill_p,q.fill_label_p)
    q['ev']=bundle['ev'].predict(q[F7])
    return q
def intraday_train():
    q=build_intraday();dates=sorted(q.day.unique());ca,te=dates[-30],dates[-20]
    print('intraday',len(q),len(dates),q.ticker.nunique(),flush=True)
    v5=load(OUT/'intraday_v5.joblib');models={};pred=[]
    metrics={'coverage':{'rows':len(q),'symbols':int(q.ticker.nunique()),'days':len(dates)},'dates':{'train':[dates[0],dates[-31]],'cal':[ca,dates[-21]],'test':[te,dates[-1]]},'checkpoints':{},'execution_enabled':False}
    for k in CHECKPOINTS:
        a=q[q.checkpoint.eq(k)];t=a[a.day.lt(ca)];c=a[a.day.ge(ca)&a.day.lt(te)];b=a[a.day.ge(te)]
        m=fit_intraday(t,c)
        c=pred_intraday(m,c);b=pred_intraday(m,b)
        for z in [c,b]:z['v5_p']=v5_pred(v5,k,z);z['momentum']=z.move+z.vwap_dist
        # One policy, chosen by calibration criteria only; do not tune after test.
        gate=stats(c,'ev',0.)
        passed=bool(gate['picks']>=25 and gate['days']>=8 and gate['filled']>=15 and gate['net_pick']>0 and gate['stress_net_pick']>0)
        b['cal_gate_pass']=passed
        b['status']='WAIT_UNVALIDATED'
        s={'train_attempts':m['train'],'cal_attempts':m['cal'],'train_fills':m['train_fills'],'cal_fills':m['cal_fills'],'cal_gate':gate,'gate_pass':passed,'test':{col:stats(b,col) for col in ['v5_p','momentum','ev','positive_p']},'test_positive_ev':stats(b,'ev',0.),'ara_champion':met(b,'v5_p')}
        z=b[eligible(b)&b.valid&b.net.notna()].copy();z['fill_label']=z.filled.astype(int)
        s['classification']={y:{'n':len(z),'base':float(z[y].mean()),'ap':float(average_precision_score(z[y],z[y+'_p'])),'auc':float(roc_auc_score(z[y],z[y+'_p'])),'brier':float(brier_score_loss(z[y],z[y+'_p']))} for y in ['fill_label','positive','bad_fill'] if z[y].nunique()==2}
        metrics['checkpoints'][str(k)]=s;models[k]=dict(m,gate_pass=passed);pred.append(b)
        print('checkpoint',k,'gate',passed,'v5',s['test']['v5_p'],'ev',s['test']['ev'],flush=True)
    dump({'models':models,'features':F7,'dates':metrics['dates'],'execution_enabled':False},NEW/'intraday_v7.joblib',compress=3)
    pd.concat(pred).to_csv(NEW/'intraday_test.csv.gz',index=False,compression='gzip')
    (NEW/'intraday_metrics.json').write_text(json.dumps(metrics,indent=2))
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--part',choices=['daily','intraday','all'],default='all');args=p.parse_args()
    with threadpool_limits(limits=4):
        if args.part in ('intraday','all'):intraday_train()
        if args.part in ('daily','all'):daily_train()
