"""AXERA V4. Rare-event ARA ranking, temporal model selection, research-only."""
from __future__ import annotations
from pathlib import Path
import argparse,json,math,hashlib
import numpy as np,pandas as pd
from joblib import load,dump
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.linear_model import LogisticRegression
from model import ROOT,DATA,OUT,REG,SPECIAL,TASKS,get_data,boardmap,feature,attach_labels,logits,evaluate,show_inventory
CUTOFF=pd.Timestamp('2026-12-21')
REF=OUT/'v3_reference'
MODEL=OUT/'ara_v4.joblib'
MIXES=(0.,.5,1.)
def extra_features(a,F):
    a=a.copy()
    F=list(F); g=a.groupby('ticker',sort=False)
    def add(n,x):a[n]=x;F.append(n)
    p=a.previous.where(a.previous>0);c=a.close.where(a.close>0)
    add('cap_progress',(a.close-p)/(a.cap_today-p).replace(0,np.nan))
    add('high_cap_progress',(a.high-p)/(a.cap_today-p).replace(0,np.nan))
    add('vol_per_frequency',np.log1p(a.volume/a.frequency.clip(lower=1)))
    add('value_per_active_day',a.log_value-a.log_med_value20)
    add('close_to_open',c/a.open.where(a.open>0)-1)
    add('no_preopen',(a.open<=0).astype(float))
    add('low_ret',a.low/p-1)
    add('near_high_today',(a.high-c)/p)
    # The prior cap formula is not verified for price <50, mask those rows here.
    a['_ara_known']=a.ara_hit.where((p>=50)&a.board.isin(REG),0)
    a['_cap_close_known']=a.ara_close.where((p>=50)&a.board.isin(REG),0)
    add('ara_lag1',g['_ara_known'].shift())
    add('ara_lag2',g['_ara_known'].shift(2))
    add('ara_last3',g['_ara_known'].transform(lambda x:x.rolling(3,min_periods=1).sum()))
    add('cap_close_last5',g['_cap_close_known'].transform(lambda x:x.rolling(5,min_periods=1).sum()))
    idx=g.cumcount()
    last=idx.where(a._ara_known.eq(1)).groupby(a.ticker,sort=False).ffill()
    add('sessions_since_ara',(idx-last).fillna(500).clip(upper=500))
    for n in (5,20,60):
        add(f'active_frac{n}',g.active.transform(lambda x:x.rolling(n,min_periods=max(3,n//3)).mean()))
        add(f'max_ret{n}',g.ret1.transform(lambda x:x.rolling(n,min_periods=max(3,n//3)).max()))
        add(f'ara_rate{n}',g['_ara_known'].transform(lambda x:x.rolling(n,min_periods=max(3,n//3)).mean()))
    add('liquidity_accel',a.log_value-g.log_value.transform(lambda x:x.shift(1).rolling(5,min_periods=3).median()))
    add('freq_accel',a.log_freq-g.log_freq.transform(lambda x:x.shift(1).rolling(5,min_periods=3).median()))
    add('prior_gap',g.gap.shift())
    add('vol_compress',a.volatility5/a.volatility20.replace(0,np.nan))
    add('range_compress',a.range_mean5/a.range_mean20.replace(0,np.nan))
    add('momentum_accel',a.mom3-a.mom10)
    # Cross sectional ranking within same trading session / liquidity tier.
    for x in ('ret1','frequency_rel20','volume_rel20','cap_progress','mom3','log_value'):
        add(x+'_tier_rank',a.groupby(['date','tier'])[x].rank(pct=True))
    eligible=a.board.isin(REG)&a.active.eq(1)&p.ge(50)
    mk=a[eligible].groupby('date').agg(mkt_large_move=('ret1',lambda x:(x>=.10).mean()),mkt_down=('ret1',lambda x:(x<=-.05).mean()))
    for col in mk.columns:
        add(col,a.date.map(mk[col]))
        add(col+'_5d',a.date.map(mk[col].rolling(5,min_periods=2).mean()))
    a[F]=a[F].replace([np.inf,-np.inf],np.nan).astype('float32')
    return a,F
def weights(t):
    # Trading-session recency, bounded 0.5–1.5, no future target information.
    ds=sorted(t.target_date.unique());d={x:i for i,x in enumerate(ds)}
    age=len(ds)-1-t.target_date.map(d).to_numpy()
    return .5+np.exp(-np.log(2)*age/180)
def learner(t,F,y,w,leaves=23,it=105):
    assert len(t)>100 and t[y].nunique()==2
    m=HistGradientBoostingClassifier(max_iter=it,learning_rate=.075,max_leaf_nodes=leaves,min_samples_leaf=65,l2_regularization=7,early_stopping=False,random_state=42,max_bins=127)
    m.fit(t[F],t[y],sample_weight=w)
    return m
def fit_components(t,F):
    w=weights(t); print('fit direct',len(t),'hits',int(t.ara.sum()),flush=True)
    direct=learner(t,F,'ara',w)
    print('fit cascade stage1',flush=True)
    stage1=learner(t,F,'up15',w,leaves=23,it=95)
    # Some regular caps round below +15%? ARA on >=50 regular has cap >=~20%;
    # include ARA explicitly in stage label only if this invariant fails => abort instead.
    assert not ((t.ara==1)&(t.up15==0)).any(),'ARA subset of +15% violated'
    high=t[t.up15.eq(1)]
    print('fit cascade stage2',len(high),flush=True)
    stage2=learner(high,F,'ara',w[t.up15.eq(1).to_numpy()],leaves=15,it=80)
    return direct,stage1,stage2
def raw_components(models,F,a):
    d,s1,s2=models;x=a[F]
    return d.predict_proba(x)[:,1],s1.predict_proba(x)[:,1]*s2.predict_proba(x)[:,1]
def mixture(raw,alpha):return (1-alpha)*raw[0]+alpha*raw[1]
def cal_features(p,a):
    # Explicit categorical rather than treating ordinal tier as linear.
    return np.column_stack([logits(p),a.tier.eq('MID'),a.tier.eq('LIQUID'),logits(p)*a.tier.eq('THIN')])
def calibrator(raw,alpha,a):
    return LogisticRegression(C=1,max_iter=400).fit(cal_features(mixture(raw,alpha),a),a.ara)
def predict_prob(models,F,alpha,cal,a):
    return cal.predict_proba(cal_features(mixture(raw_components(models,F,a),alpha),a))[:,1]
def score(a,p):
    q=a.copy();q['ara_p']=p;return q
def top_objective(m):
    return .50*m['top']['3']['precision_conservative']+.30*m['top']['10']['precision_conservative']+.20*m['ap']
def wilson(h,n):
    if not n:return (0.,1.)
    z=1.96;p=h/n;den=1+z*z/n;c=(p+z*z/(2*n))/den
    s=z*math.sqrt(p*(1-p)/n+z*z/(4*n*n))/den
    return max(0.,c-s),min(1.,c+s)
def gate_candidates(q):
    return q[q.tier.isin(['LIQUID','MID'])].sort_values(['target_date','ara_p','ticker'],ascending=[True,False,True]).groupby('target_date').head(3)
def gate_stats(q,threshold):
    g=gate_candidates(q);g=g[g.ara_p>=threshold]
    h=int((g.valid&g.ara.eq(1)).sum());n=len(g)
    return {'threshold':threshold,'picks':n,'verified':int(g.valid.sum()),'hits':h,'days':int(g.target_date.nunique()),'precision':h/n if n else None,'wilson95':wilson(h,n)}
def choose_gate(q):
    ss=[gate_stats(q,p) for p in [.05,.075,.1,.15,.20,.30,.40]]
    # Descriptive lower bound, not an independent confidence guarantee after threshold selection.
    good=[s for s in ss if s['picks']>=30 and s['days']>=15 and s['wilson95'][0]>=.15]
    return (min(good,key=lambda x:x['threshold'])['threshold'] if good else None),ss
def cal_bins(q):
    v=q[q.valid].copy();rows=[]
    for tier,b in [('ALL',v),*list(v.groupby('tier'))]:
        for bin_,g in b.groupby(pd.cut(b.ara_p,[0,.01,.025,.05,.1,.2,.4,1],include_lowest=True),observed=True):
            n=len(g);h=int(g.ara.sum());rows.append({'tier':tier,'interval':str(bin_),'n':n,'hits':h,'mean_p':float(g.ara_p.mean()),'actual':h/n,'wilson95':wilson(h,n)})
    return rows
def metrics_pair(a,ref):
    # Exactly same rows (including unresolved outcomes), labels must match when valid.
    q=a.merge(ref[['target_date','ticker','ara_p','ara','valid']].rename(columns={'ara_p':'v3_p','ara':'v3_label','valid':'v3_valid'}),on=['target_date','ticker'],validate='one_to_one')
    q['valid']=q.valid&q.v3_valid&q.ara.eq(q.v3_label)
    result={'rows':len(q),'valid':int(q.valid.sum()),'v3':evaluate(q,'ara','v3_p'),'v4':evaluate(q,'ara'),'tiers':{}}
    for k,b in q.groupby('tier'):
        result['tiers'][k]={'v3':evaluate(b,'ara','v3_p'),'v4':evaluate(b,'ara')}
    # Paired block bootstrap over sessions, to expose noisy gains.
    rng=np.random.default_rng(42);days=sorted(q.target_date.unique());diffs={}
    for k in [1,3,5,10]:
        out=[]
        for col in ['v3_p','ara_p']:
            p=q.sort_values(['target_date',col,'ticker'],ascending=[True,False,True]).groupby('target_date').head(k)
            out.append(p.assign(h=p.valid&p.ara.eq(1)).groupby('target_date').h.sum().reindex(days,fill_value=0).to_numpy())
        d=out[1]-out[0];ix=(rng.integers(0,len(d),(4000,math.ceil(len(d)/5),1))+np.arange(5))%len(d)
        s=d[ix.reshape(4000,-1)[:,:len(d)]].sum(axis=1)
        diffs[str(k)]={'delta_hits':int(d.sum()),'block_bootstrap_95':np.quantile(s,[.025,.975]).tolist()}
    result['paired_bootstrap']=diffs
    return result
def prepare():
    raw,dates=get_data();old=boardmap('board_2026-12-21.json')
    a,F=feature(raw,old);a,F=extra_features(a,F);a=attach_labels(a,dates)
    return raw,dates,a,F
def split(a,start,end=None,valid=True):
    m=a.eligible&a.target_date.notna()
    if start is not None:m &= a.target_date.ge(start)
    if end is not None:m &= a.target_date.lt(end)
    if valid:m &= a.valid
    return a[m].copy()
def train(a,F,dates):
    prior=[d for d in dates if d<=CUTOFF];test_start=prior[-60];select_start=prior[-120];cal_start=prior[-180]
    # selection: earlier training, disjoint calibration and selection block.
    train1=split(a,None,cal_start);cal1=split(a,cal_start,select_start);sel=split(a,select_start,test_start,valid=False)
    models=fit_components(train1,F);raw_cal=raw_components(models,F,cal1);raw_sel=raw_components(models,F,sel)
    results={};scores={}
    for x in MIXES:
        cal=calibrator(raw_cal,x,cal1);q=score(sel,cal.predict_proba(cal_features(mixture(raw_sel,x),sel))[:,1])
        met=evaluate(q,'ara');results[str(x)]=met;scores[x]=top_objective(met)
    alpha=max(MIXES,key=lambda x:(scores[x],-x))
    print('selected alpha',alpha,'scores',scores,flush=True)
    del models,train1,cal1,sel
    # Final retrospective benchmark. Fit before test, use only the previous window for calibration.
    t=split(a,None,select_start);c=split(a,select_start,test_start)
    models=fit_components(t,F);cal=calibrator(raw_components(models,F,c),alpha,c)
    qc=score(c,predict_prob(models,F,alpha,cal,c));threshold,grid=choose_gate(qc)
    test=split(a,test_start,CUTOFF+pd.Timedelta(days=1),valid=False)
    q=score(test,predict_prob(models,F,alpha,cal,test))
    ref=pd.read_csv(REF/'validation_predictions.csv',parse_dates=['target_date'])
    pair=metrics_pair(q,ref)
    m={'n_features':len(F),'data_sessions':len(dates),'selection_windows':{'train_before':str(cal_start.date()),'cal_from':str(cal_start.date()),'selection_from':str(select_start.date()),'test_from':str(test_start.date()),'test_to':str(CUTOFF.date())},'selection':results,'selection_objectives':{str(k):v for k,v in scores.items()},'selected_cascade_weight':alpha,'test_pair':pair,'test_calibration_bins':cal_bins(q),'priority_gate':{'threshold':threshold,'cal_grid':grid,'test':gate_stats(q,threshold) if threshold is not None else None},'limitations':['historical board snapshot not point-in-time','test period already inspected in V2/V3; retrospective only','no order book or execution labels']}
    q[['target_date','ticker','tier','close','cap_next','valid','ara','ara_p']].to_csv(OUT/'v4_validation_predictions.csv',index=False)
    dump({'models':models,'features':F,'alpha':alpha,'cal':cal,'cutoff':str((test_start-pd.Timedelta(days=1)).date())},OUT/'v4_benchmark_model.joblib',compress=3)
    json.dump(m,open(OUT/'v4_metrics.json','w'),indent=2)
    print('retrospective V3/V4',[(k,pair['v3']['top'][k]['hits'],pair['v4']['top'][k]['hits']) for k in ['1','3','5','10']],flush=True)
    del t,c,test,q,qc,models
    # Deployment uses only completed data, through latest target date. Not used in backtest.
    prod_cal=dates[-60];t=split(a,None,prod_cal);c=split(a,prod_cal,dates[-1]+pd.Timedelta(days=1))
    models=fit_components(t,F);cal=calibrator(raw_components(models,F,c),alpha,c)
    qc=score(c,predict_prob(models,F,alpha,cal,c));th,grid=choose_gate(qc)
    # Gate is a watchlist filter, not a trading signal. Historical test gate and deployment gate separate.
    gate_test=m['priority_gate']['test']
    passed=bool(gate_test and gate_test['picks']>=30 and gate_test['days']>=15 and gate_test['wilson95'][0]>=.15)
    proposed_th=th; th=th if passed else None
    m['deployment']={'as_of':str(dates[-1].date()),'train_before':str(prod_cal.date()),'priority_threshold':th,'candidate_threshold':proposed_th,'retrospective_gate_pass':passed,'priority_cal_grid':grid}
    # Preserve diagnostic calibration counts from independent retrospective test.
    artifact={'models':models,'features':F,'alpha':alpha,'cal':cal,'cutoff':str(dates[-1].date()),'priority_threshold':th,'calibration_bins':m['test_calibration_bins']}
    dump(artifact,MODEL,compress=3)
    json.dump(m,open(OUT/'v4_metrics.json','w'),indent=2)
    return artifact
def inventory(raw,dates,artifact):
    old=boardmap('board_2026-12-21.json');current=boardmap('board_2026-12-28.json')
    b,F0=feature(raw,current);b,F=extra_features(b,F0)
    latest=b[b.date==dates[-1]].copy();latest['board_old']=latest.ticker.map(old).fillna('UNKNOWN')
    # Use V3's exact eligibility and scores for comparator and other targets.
    v3models,v3f,_=load(REF/'daily_model.joblib')
    z=show_inventory(latest,v3models,v3f,current).rename(columns={'ara_p':'v3_ara_p','up5_p':'v3_up5_p','up10_p':'v3_up10_p','up15_p':'v3_up15_p'})
    assert F==artifact['features']
    eligible=z[z.status.str.startswith('SCORED')].ticker
    q=latest[latest.ticker.isin(eligible)].copy();q['v4_ara_p']=predict_prob(artifact['models'],F,artifact['alpha'],artifact['cal'],q)
    z=z.merge(q[['ticker','v4_ara_p']],on='ticker',how='left',validate='one_to_one')
    z['rank_v4']=z.v4_ara_p.rank(method='first',ascending=False).astype('Int64')
    z['rank_v3']=z.v3_ara_p.rank(method='first',ascending=False).astype('Int64')
    z['rank_v4_liquid']=z.v4_ara_p.where(z.tier.eq('LIQUID')).rank(method='first',ascending=False).astype('Int64')
    z['rank_v4_mid_liquid']=z.v4_ara_p.where(z.tier.isin(['MID','LIQUID'])).rank(method='first',ascending=False).astype('Int64')
    z['research_status']=np.where(z.v4_ara_p.notna(),'WATCH_MODEL_ONLY','WAIT_UNSCORED')
    z.loc[z.tier.eq('THIN')&z.v4_ara_p.notna(),'research_status']='WATCH_THIN_NO_EXECUTION'
    th=artifact['priority_threshold']
    if th is not None:z.loc[z.rank_v4_mid_liquid.le(3).fillna(False)&z.v4_ara_p.ge(th),'research_status']='PRIORITY_WATCH_NOT_ENTRY'
    z['rank_change_v4_vs_v3']=z.rank_v3-z.rank_v4
    z=z.sort_values(['v4_ara_p','ticker'],ascending=[False,True],na_position='last')
    z.to_csv(OUT/'screen_v4_latest.csv',index=False)
    z[z.v4_ara_p.notna()].head(25).to_csv(OUT/'shortlist_v4_broad.csv',index=False)
    z[z.tier.isin(['MID','LIQUID'])&z.v4_ara_p.notna()].head(25).to_csv(OUT/'shortlist_v4_mid_liquid.csv',index=False)
    print('coverage',z.research_status.value_counts().to_dict(),flush=True)
    return z
def main():
    p=argparse.ArgumentParser();p.add_argument('--score-only',action='store_true');args=p.parse_args()
    raw,dates,a,F=prepare()
    print('features',len(F),'days',len(dates),flush=True)
    artifact=load(MODEL) if args.score_only else train(a,F,dates)
    assert artifact['features']==F
    z=inventory(raw,dates,artifact)
    print(z[['ticker','tier','close','v3_ara_p','v4_ara_p','research_status']].head(10).to_string(index=False),flush=True)
if __name__=='__main__':main()
