"""AXERA V8: expanded intraday research, strict execution proxy, no automatic orders."""
from pathlib import Path
import json,math,argparse
import numpy as np,pandas as pd
from sklearn.ensemble import HistGradientBoostingClassifier,HistGradientBoostingRegressor
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import average_precision_score,roc_auc_score,brier_score_loss
from joblib import dump,load
from threadpoolctl import threadpool_limits
from model import DATA,OUT,REG,boardmap,cap as old_cap
from intraday import tick,load_daily
from intraday_v5 import F,PRIOR,CHECKPOINTS,read_bars,load_priors,window_vol,make_features,ranks,met
from model_v6 import v5_pred
from model_v7 import F7,eligible as elig7,pred_intraday as pred7
ROOT=Path(__file__).resolve().parent
NEW=ROOT/'output_v8';BARS=ROOT/'data_v8'/'bars'
NEW.mkdir(exist_ok=True);SEED=42
CUTOFF='2026-12-21';CAL='2026-11-10';TEST='2026-11-24'
PATH_F=['path_return','pullback','last_body','last_range','path_volatility','price_vs_ref','distance_to_opening_low']
CROSS_F=['move_vs_median','market_breadth','market_mean_move','rvol_rank','value_rank','vwap_rank','progress_rank']
FEATURES=F7+PATH_F+CROSS_F
def ceil_tick(p,t):return int(math.ceil((p-1e-9)/t)*t)
def floor_tick(p,t):return int(math.floor((p+1e-9)/t)*t)
def valid_tick(p,t):return abs(p/t-round(p/t))<1e-7
def regular_cap(ref):
    # Regular boards, ref >=50; use prior-close tick for the entire trading day.
    p=35 if ref<=200 else 25 if ref<=5000 else 20
    return int((int(ref)*(100+p))//(100*int(tick(ref)))*int(tick(ref)))
def conservative_cap(ref):
    return min(int(old_cap(ref)),regular_cap(ref))
def ara_label(high,lo_cap,hi_cap,geometry_ok):
    # Do not call an event ARA or a non-ARA when rounding hypotheses disagree.
    valid=bool(geometry_ok and (lo_cap==hi_cap or high<lo_cap))
    return valid,int(valid and high==lo_cap)

def sim(r,k,x,lag=10,slip_ticks=1,buy_fee=.0015,sell_fee=.0025,lot=1,participation=.01):
    """One-lot proxy only. Never infer queue execution from OHLC. Delay then next 5m open.
    Bar min-volume threshold is a hypothetical participation constraint, not known before order.
    Treat off-tick or absent data as unverified. Expiry at 30 min, SL first on ambiguous bar.
    """
    start=k+lag+5;unit=int(tick(x['reference']));min_vol=max(lot*100/participation,lot*100)
    base=dict(reason='unverified',filled=False,net=np.nan,entry=np.nan,exit=np.nan,stop=np.nan,target=np.nan,entry_minute=start,exit_minute=np.nan)
    if start not in r:return base
    op,h,l,c,v=r[start]
    if not all(valid_tick(z,unit) for z in [op,h,l,c]) or not (l<=op<=h):return base
    entry=ceil_tick(op,unit)+slip_ticks*unit
    limit=max(floor_tick(x['signal_price']*1.01,unit),x['signal_price']+unit)
    target=ceil_tick(entry*1.03,unit);stop=floor_tick(entry*.98,unit)
    base.update(entry=entry,target=target,stop=stop)
    if v<min_vol or h<entry or entry>limit or target>x['cap'] or entry>=x['cap']:
        return dict(base,reason='no_fill',net=0.)
    pending_stop=False
    for j in range(start,start+30,5):
        if j not in r:return base
        o,hi,lo,close,vol=r[j]
        if not all(valid_tick(z,unit) for z in [o,hi,lo,close]):return base
        pending_stop|=lo<=stop
        if vol<min_vol:continue
        # If a stop triggered during insufficient liquidity, we assume a worse open when tradable.
        if pending_stop:ex=max(unit,floor_tick(min(stop,o),unit)-slip_ticks*unit);reason='stop'
        elif j>start and hi>=target:ex=max(unit,target-slip_ticks*unit);reason='tp'
        elif j==start+25:ex=max(unit,floor_tick(close,unit)-slip_ticks*unit);reason='time'
        else:continue
        return dict(base,reason=reason,filled=True,exit=ex,exit_minute=j,net=ex*(1-sell_fee)/(entry*(1+buy_fee))-1)
    return base

def outcome_aligned(result,r,row):
    # Official high and low are outcome quality checks only, never signal features.
    if result['reason']=='unverified':return False
    begin=result['entry_minute']
    end=int(result['exit_minute']) if result['filled'] else begin
    return all(j in r and row.low<=r[j][2]<=r[j][1]<=row.high for j in range(begin,end+1,5))

def path_features(r,k,x):
    w=np.array([r[j] for j in range(600,k,5)])
    c=w[-1,3];prev=w[-1,0]
    return dict(path_return=c/w[0,0]-1,pullback=c/w[:,1].max()-1,last_body=c/prev-1,last_range=(w[-1,1]-w[-1,2])/c,path_volatility=float(np.std(np.diff(np.log(w[:,3])))) if len(w)>1 else 0.,price_vs_ref=c/x['reference']-1,distance_to_opening_low=c/w[:,2].min()-1)

def enrich_cross(q):
    q=q.copy();g=q.groupby(['day','checkpoint'])
    q['move_vs_median']=q.move-g.move.transform('median')
    q['market_breadth']=g.move.transform(lambda x:(x>0).mean())
    q['market_mean_move']=g.move.transform('mean')
    for col,name in [('rvol','rvol_rank'),('log_value','value_rank'),('vwap_dist','vwap_rank'),('progress','progress_rank')]:
        q[name]=g[col].rank(pct=True)
    q[FEATURES]=q[FEATURES].replace([np.inf,-np.inf],np.nan)
    return q

def build(paths):
    d=load_daily();pri=load_priors();boards=boardmap('board_2026-12-21.json');records=[];seen=set();quality=[]
    for f in paths:
        meta,ds=read_bars(json.load(open(f)));t=meta['symbol'].split('.')[0]
        if t in seen:continue
        seen.add(t)
        if boards.get(t) not in REG:continue
        hist={k:[] for k in CHECKPOINTS};n=0
        for day,r in sorted(ds.items()):
            if day>CUTOFF:break
            for k in CHECKPOINTS:
                vol=window_vol(r,k);old=hist[k].copy()
                if vol is not None and vol>0:hist[k].append(vol)
                if (t,day) not in pri.index or (t,day) not in d.index:continue
                row=d.loc[(t,day)];p=pri.loc[(t,day)];ref=float(row.previous)
                if ref!=p.close or ref<50:continue
                alt=regular_cap(ref);lower=min(float(p.cap_next),alt);upper=max(float(p.cap_next),alt)
                x=make_features(r,k,ref,lower,p.p3,p.p4,row.prev_ret,row.prev_log_value,old)
                if x is None:continue
                geometry_ok=bool(row.high<=upper and row.volume>0 and x['opening_high']<=row.high and x['opening_low']>=row.low)
                valid,ara=ara_label(row.high,lower,upper,geometry_ok)
                x.update(day=day,checkpoint=k,ticker=t,tier=p.tier,valid=valid,ara=ara,geometry_ok=geometry_ok,cap_ambiguous_event=bool(geometry_ok and lower!=upper and row.high>=lower),cost_floor=.004+2*x['tick_pct'],origin='expanded' if f.parent==BARS else 'legacy',prior_cap=float(p.cap_next),cap_changed=bool(p.cap_next!=regular_cap(ref)))
                x.update(path_features(r,k,x))
                x.update(sim(r,k,x))
                stress=sim(r,k,x,lag=15,slip_ticks=2,buy_fee=.0025,sell_fee=.0035,participation=.005)
                x['stress_net']=stress['net'];x['stress_reason']=stress['reason']
                if not outcome_aligned(x,r,row):x.update(reason='unverified',filled=False,net=np.nan)
                if not outcome_aligned(stress,r,row):x.update(stress_net=np.nan,stress_reason='unverified')
                # Invalid reference alignment is unverified, never converted into zero P&L.
                if not geometry_ok:x.update(reason='unverified',filled=False,net=np.nan,stress_net=np.nan,stress_reason='unverified')
                x['positive']=int(x['filled'] and x['net']>0)
                x['bad_fill']=int(x['filled'] and x['net']<=0)
                x['fill_label']=int(x['filled'])
                records.append(x);n+=1
        quality.append(dict(ticker=t,rows=n,origin='expanded' if f.parent==BARS else 'legacy'))
    pd.DataFrame(quality).to_csv(NEW/'ticker_coverage.csv',index=False)
    return enrich_cross(pd.DataFrame(records).sort_values(['checkpoint','day','ticker']).reset_index(drop=True))

def eligible(q):
    # Same signal screen for all challengers, before execution outcomes are known.
    return elig7(q) & q.signal_price.ge(50) & q.distance_cap.ge(.05) & (q.reference.map(tick)/q.signal_price).le(.01)
def fit_cls(t,c,y,fs=FEATURES,it=45):
    if t[y].nunique()<2:return {'constant':float(t[y].mean())}
    m=HistGradientBoostingClassifier(max_iter=it,learning_rate=.075,max_leaf_nodes=19,min_samples_leaf=45,l2_regularization=6,early_stopping=False,random_state=SEED).fit(t[fs],t[y])
    def lp(a):
        p=np.clip(m.predict_proba(a[fs])[:,1],1e-7,1-1e-7);return np.log(p/(1-p)).reshape(-1,1)
    cal=LogisticRegression(C=1,max_iter=500).fit(lp(c),c[y]) if c[y].nunique()==2 else None
    return {'model':m,'cal':cal,'fs':fs}
def pred_cls(m,q):
    if 'constant' in m:return np.full(len(q),m['constant'])
    p=np.clip(m['model'].predict_proba(q[m['fs']])[:,1],1e-7,1-1e-7)
    return m['cal'].predict_proba(np.log(p/(1-p)).reshape(-1,1))[:,1] if m['cal'] is not None else p
def fit(t,c):
    tt=t[eligible(t)&t.net.notna()].copy();cc=c[eligible(c)&c.net.notna()].copy()
    m={y:fit_cls(tt,cc,y) for y in ['fill_label','positive','bad_fill']}
    ev=HistGradientBoostingRegressor(max_iter=55,learning_rate=.06,max_leaf_nodes=15,min_samples_leaf=35,l2_regularization=8,early_stopping=False,random_state=SEED).fit(tt[FEATURES],tt.net.clip(-.2,.1))
    # Independent prospective ranking challenger uses ARA label and all valid tradable-board candidates,
    # not the economic execution outcomes.
    a=fit_cls(t[t.valid],c[c.valid],'ara',it=55)
    return {'economic':m,'ev':ev,'ara':a,'train_econ':len(tt),'cal_econ':len(cc),'train_fills':int(tt.filled.sum()),'cal_fills':int(cc.filled.sum())}
def predictions(m,q,v5,v7,k):
    q=q.copy()
    q['v5_ara']=v5_pred(v5,k,q);q['v8_ara']=pred_cls(m['ara'],q)
    a=pred7(v7['models'][k],q)
    q['v7_ev']=a.ev;q['v7_positive']=a.positive_p
    for y,p in m['economic'].items():q['v8_'+y]=pred_cls(p,q)
    q['v8_positive']=np.minimum(q.v8_positive,q.v8_fill_label)
    q['v8_bad_fill']=np.minimum(q.v8_bad_fill,q.v8_fill_label)
    q['v8_ev']=m['ev'].predict(q[FEATURES])
    q['momentum']=q.move+q.vwap_dist
    # For comparison only: estimated net utility favors both EV and positive-fill chance.
    q['v8_utility']=q.v8_ev+.01*q.v8_positive-.01*q.v8_bad_fill
    return q
def stats(q,col,gate=False):
    e=q[eligible(q)].copy()
    if gate:e=e[e[col]>0] # EV only as calibrated gate, not probability values
    s=ranks(e,col,3);f=s[s.filled];n=len(s)
    days=s.groupby('day').net.apply(lambda a:a.fillna(-.03).mean())
    return {'picks':n,'days':int(s.day.nunique()),'filled':len(f),'no_fill':int(s.reason.eq('no_fill').sum()),'unknown':int(s.net.isna().sum()),'positive':int(f.net.gt(0).sum()),'mean_net_fill':float(f.net.mean()) if len(f) else None,'mean_net_pick':float(s.net.fillna(-.03).mean()) if n else None,'stress_net_pick':float(s.stress_net.fillna(-.03).mean()) if n else None,'positive_days':int(days.gt(0).sum()),'median_day_net':float(days.median()) if n else None}
def probability_diagnostics(q,col):
    v=q[q.valid];p=v[col];y=v.ara
    if not len(v):return {}
    bins=[]
    for _,x in v.groupby(pd.cut(p,[0,.001,.005,.01,.025,.05,.1,.25,.5,1],include_lowest=True),observed=True):
        bins.append({'n':len(x),'pred':float(x[col].mean()),'actual':float(x.ara.mean())})
    return {'base_rate':float(y.mean()),'brier':float(brier_score_loss(y,p)),'bins':bins}
def day_boot(q,a,b):
    # Paired block by session, avoid treating stocks as independent trials.
    e=q[eligible(q)];days=sorted(e.day.unique())
    def day(c):
        return ranks(e,c,3).assign(adj=lambda x:x.net.fillna(-.03)).groupby('day').adj.mean().reindex(days).fillna(0.).to_numpy()
    d=day(b)-day(a);rng=np.random.default_rng(SEED)
    mm=d[rng.integers(0,len(d),(5000,len(d)))].mean(1)
    return {'mean_delta':float(d.mean()),'bootstrap95':np.quantile(mm,[.025,.975]).tolist(),'days':len(days)}
def train(q):
    v5=load(OUT/'intraday_v5.joblib');v7=load(ROOT/'output_v7'/'intraday_v7.joblib')
    dates=sorted(q.day.unique());models={};pred=[];rows=[]
    metrics={'coverage':{'observations':len(q),'symbols':int(q.ticker.nunique()),'sessions':len(dates),'expanded_symbols':int(q[q.origin.eq('expanded')].ticker.nunique()),'cap_disagreement_rows':int(q.cap_changed.sum()),'ambiguous_ara_rows':int(q.cap_ambiguous_event.sum()),'legacy_symbols':int(q[q.origin.eq('legacy')].ticker.nunique())},'dates':{'train':[dates[0],max(x for x in dates if x<CAL)],'cal':[CAL,max(x for x in dates if x<TEST)],'test':[TEST,dates[-1]]},'per_checkpoint':{},'execution_enabled':False,'validation':'retrospective same dates as previous versions, expanded universe; no independent forward evidence'}
    for k in CHECKPOINTS:
        a=q[q.checkpoint.eq(k)];t=a[a.day.lt(CAL)];c=a[a.day.ge(CAL)&a.day.lt(TEST)];b=a[a.day.ge(TEST)]
        m=fit(t,c);c=predictions(m,c,v5,v7,k);b=predictions(m,b,v5,v7,k)
        names=['v5_ara','momentum','v7_ev','v7_positive','v8_ev','v8_positive','v8_utility']
        cal={col:stats(c,col) for col in names}
        gate=stats(c,'v8_ev',True)
        passed=bool(gate['picks']>=25 and gate['days']>=8 and gate['filled']>=15 and gate['mean_net_pick']>0 and gate['stress_net_pick']>0)
        # Champion remains V5 irrespective of repeat test; diagnostic candidate only.
        score={'train_econ':m['train_econ'],'cal_econ':m['cal_econ'],'train_fills':m['train_fills'],'cal_fills':m['cal_fills'],'calibration':cal,'gate':gate,'gate_pass':passed,'test':{col:stats(b,col) for col in names},'test_positive_ev':stats(b,'v8_ev',True),'ara_cal':{x:met(c,x) for x in ['v5_ara','v8_ara']},'ara_test':{x:met(b,x) for x in ['v5_ara','v8_ara']},'legacy_subset_test':{col:stats(b[b.origin.eq('legacy')],col) for col in names},'expanded_subset_test':{col:stats(b[b.origin.eq('expanded')],col) for col in names},'expanded_subset_ara':{x:met(b[b.origin.eq('expanded')],x) for x in ['v5_ara','v8_ara']},'probability_diag':{x:probability_diagnostics(b,x) for x in ['v5_ara','v8_ara']},'paired_ev_vs_v5':day_boot(b,'v5_ara','v8_ev'),'paired_ev_vs_v7':day_boot(b,'v7_ev','v8_ev')}
        metrics['per_checkpoint'][str(k)]=score
        m['gate_pass']=passed;m['execution_enabled']=False;models[k]=m
        b['research_status']='WAIT_RESEARCH_ONLY';pred.append(b)
        print(k,'gate',passed,'ARA',[(x,score['ara_test'][x]['top']['3']['hits']) for x in ['v5_ara','v8_ara']],'ECON',[(x,round(score['test'][x]['mean_net_pick']*100,3),score['test'][x]['filled']) for x in names],flush=True)
        for model,x in score['ara_test'].items():
            rows.append(dict(module='ara',checkpoint_wita=f'{k//60:02d}:{k%60:02d}',model=model,picks=x['top']['3']['picks'],hits=x['top']['3']['hits'],precision_pct=x['top']['3']['precision']*100,average_precision_pct=x['ap']*100 if x['ap'] is not None else None,gate_pass=passed))
        for model,x in score['test'].items():
            rows.append(dict(module='economic',checkpoint_wita=f'{k//60:02d}:{k%60:02d}',model=model,picks=x['picks'],fills=x['filled'],positive=x['positive'],unknown=x['unknown'],no_fill=x['no_fill'],net_pick_pct=x['mean_net_pick']*100 if x['mean_net_pick'] is not None else None,net_fill_pct=x['mean_net_fill']*100 if x['mean_net_fill'] is not None else None,stress_net_pick_pct=x['stress_net_pick']*100 if x['stress_net_pick'] is not None else None,gate_pass=passed))
    dump({'models':models,'features':FEATURES,'dates':metrics['dates'],'execution_enabled':False},NEW/'v8_models.joblib',compress=3)
    pd.concat(pred).to_csv(NEW/'test_predictions.csv.gz',index=False,compression='gzip')
    (NEW/'metrics.json').write_text(json.dumps(metrics,indent=2))
    pd.DataFrame(rows).to_csv(NEW/'Axera-V8-Backtest.csv',index=False)
if __name__=='__main__':
    with threadpool_limits(limits=4):
        paths=sorted((DATA/'bars').glob('*.json'))+sorted(BARS.glob('*.json'))
        print('raw files',len(paths),flush=True);q=build(paths);print('observations',len(q),'symbols',q.ticker.nunique(),flush=True);train(q)
