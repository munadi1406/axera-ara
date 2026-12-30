"""V6: ARA hard-negative ranker and separate economic value estimator. Research only."""
from pathlib import Path
import json,math
import numpy as np,pandas as pd
from joblib import load,dump
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression,Ridge
from sklearn.ensemble import HistGradientBoostingRegressor
from sklearn.metrics import roc_auc_score,average_precision_score,brier_score_loss
from intraday_v5 import build,F,PRIOR,CHECKPOINTS,met,ranks,logit,sigmoid
from intraday import up_tick,down_tick
from model import OUT
SEED=42
FF=F+PRIOR+['cost_floor','headroom_to_cost','range_to_headroom','relative_volume_value']
def enrich(a):
    a=a.copy()
    a['cost_floor']=.004+2*a.tick_pct
    a['headroom_to_cost']=a.distance_cap/a.cost_floor
    a['range_to_headroom']=a['range']/a.distance_cap.clip(lower=.005)
    a['relative_volume_value']=a.log_value+a.log_rvol.fillna(0)
    return a
def elig(a):
    return a.tier.isin(['MID','LIQUID'])&a.distance_cap.ge(.05)&a.tick_pct.le(.01)&a.rvol.ge(1)
def preprocessor():return make_pipeline(SimpleImputer(strategy='median',add_indicator=True),StandardScaler())
def logistic(t,features,y,C=.2):
    return make_pipeline(SimpleImputer(strategy='median',add_indicator=True),StandardScaler(),LogisticRegression(C=C,max_iter=1000)).fit(t[features],t[y])
def rank_fit(t,c):
    # Within-session pairwise ranking: sample hard negatives by prior/price progress plus random negatives.
    pp=preprocessor().fit(t[FF]);x=pp.transform(t[FF]);y=t.ara.to_numpy()
    rng=np.random.default_rng(SEED);diff=[]
    for day,ix in t.groupby('day').indices.items():
        ix=np.asarray(ix);pos=ix[y[ix]==1];neg=ix[y[ix]==0]
        if len(neg)==0:continue
        sub=t.iloc[neg]
        hard=sub.prior_p.rank(pct=True).to_numpy()+sub.progress.rank(pct=True).to_numpy()
        fixed=neg[np.argsort(-hard)[:25]]
        for p in pos:
            random=rng.choice(neg,size=min(50,len(neg)),replace=False)
            n=np.unique(np.r_[fixed,random])
            diff.append(x[p]-x[n])
    d=np.concatenate(diff);xx=np.r_[d,-d];yy=np.r_[np.ones(len(d)),np.zeros(len(d))]
    pair=LogisticRegression(C=.05,fit_intercept=False,max_iter=1000).fit(xx,yy)
    raw=pair.decision_function(pp.transform(c[FF])).reshape(-1,1)
    # Calibration to historical natural base rate; never train to sampled prevalence.
    cal=LogisticRegression(C=1,max_iter=1000).fit(raw,c.ara)
    return {'pp':pp,'pair':pair,'cal':cal,'features':FF,'pairs':len(d)}
def predict_r(m,a):
    r=m['pair'].decision_function(m['pp'].transform(a[m['features']])).reshape(-1,1)
    return m['cal'].predict_proba(r)[:,1]
def v5_pred(bundle,k,a):
    mo,f,shift=bundle['models'][(k,'fusion')]
    return sigmoid(logit(mo.predict_proba(a[f])[:,1])+shift)
def ara_objective(q,col):
    m=met(q,col)
    return .6*m['top']['3']['precision']+.25*m['top']['10']['precision']+.15*m['ap']
def economics_fit(t):
    a=t[elig(t)&(t.filled|t.reason.eq('no_fill'))].copy()
    a['fill_label']=a.filled.astype(int)
    f=a[a.filled].copy();f['pos_label']=f.net.gt(0).astype(int)
    clf=logistic(a,FF,'fill_label',C=.25)
    positive=logistic(f,FF,'pos_label',C=.2)
    pp=preprocessor().fit(f[FF]);z=pp.transform(f[FF])
    ridge=Ridge(alpha=80).fit(z,f.net)
    tree=HistGradientBoostingRegressor(max_iter=75,learning_rate=.07,max_leaf_nodes=15,min_samples_leaf=50,l2_regularization=4,early_stopping=False,random_state=SEED).fit(z,f.net)
    return {'fill':clf,'positive':positive,'pp':pp,'ridge':ridge,'tree':tree,'features':FF,'train_attempts':len(a),'train_fills':len(f)}
def pred_econ(m,a):
    fs=m['features'];p=m['fill'].predict_proba(a[fs])[:,1];q=m['positive'].predict_proba(a[fs])[:,1];z=m['pp'].transform(a[fs])
    return {'p_fill_model':p,'p_positive_given_fill':q,'p_positive_attempt':p*q,'ev_ridge':p*m['ridge'].predict(z),'ev_tree':p*m['tree'].predict(z)}
def score_all(a,r,e,v5,k):
    a=a.copy();a['v5_p']=v5_pred(v5,k,a);a['rank_p']=predict_r(r,a)
    for n,v in pred_econ(e,a).items():a[n]=v
    return a
def stress(a):
    # A cost sensitivity, not a claim that the extra entry slippage could actually fill.
    f=a[a.filled];d=pd.Series(0.,index=a.index,dtype=float)
    if len(f):
        ex=f.exit.map(down_tick);entry=f.entry.map(up_tick)
        d.loc[f.index]=ex*(1-.0035)/(entry*(1+.0025))-1
    d.loc[~a.filled&~a.reason.eq('no_fill')]=np.nan
    return d
def risk_returns(a):
    a=a.copy();a['attempt_net']=a.net.where(a.filled,0.);a.loc[~a.filled&~a.reason.eq('no_fill'),'attempt_net']=np.nan
    a['stress_net']=stress(a)
    return a
def econ_stats(a,col,threshold=None):
    q=a[elig(a)].copy()
    if threshold is not None:q=q[q[col]>threshold]
    a=ranks(q,col,3)
    f=a[a.filled];known=a.attempt_net.notna();n=len(a);unk=n-int(known.sum())
    # Unknown is explicitly modeled as a sensitivity penalty of 3% per attempted position, not actual observed P&L.
    return {'picks':n,'days':int(a.day.nunique()),'fills':len(f),'no_fill':int(a.reason.eq('no_fill').sum()),'unverified':unk,'positive_fills':int(f.net.gt(0).sum()),'mean_net_per_fill':float(f.net.mean()) if len(f) else None,'net_per_known_attempt':float(a.attempt_net.mean()) if known.any() else None,'net_per_pick_with_missing_penalty':float(a.attempt_net.fillna(-.03).mean()) if n else None,'stress_net_per_pick_with_missing_penalty':float(a.stress_net.fillna(-.03).mean()) if n else None}
def paired_top(q,a,b,k=3):
    # Day-level paired differences, not independent ticker rows.
    ds=sorted(q.day.unique());rng=np.random.default_rng(SEED)
    def per(col):
        r=ranks(q,col,k)
        return r.assign(h=r.valid&r.ara.eq(1)).groupby('day').h.sum().reindex(ds,fill_value=0).to_numpy()
    delta=per(b)-per(a);sim=delta[rng.integers(0,len(ds),(5000,len(ds)))].sum(axis=1)
    return {'extra_hits':int(delta.sum()),'bootstrap95':np.quantile(sim,[.025,.975]).tolist()}
def train(df):
    df=risk_returns(enrich(df));dates=sorted(df.day.unique())
    ca=dates[-30];te=dates[-20];v5=load(OUT/'intraday_v5.joblib')
    metout={'coverage':{'symbols':int(df.ticker.nunique()),'sessions':len(dates),'stock_checkpoint_rows':len(df)},'dates':{'train':[dates[0],dates[-31]],'cal':[ca,dates[-21]],'test':[te,dates[-1]]},'checkpoint':{},'promotion':'RESEARCH_ONLY','method':'calibration-only model choice; no test-based selection','prospective_sessions':0}
    models={};allpred=[]
    for k in CHECKPOINTS:
        a=df[df.checkpoint.eq(k)];train=a[a.day.lt(ca)];cal=a[a.day.ge(ca)&a.day.lt(te)];test=a[a.day.ge(te)]
        r=rank_fit(train[train.valid],cal[cal.valid]);e=economics_fit(train)
        c=score_all(cal,r,e,v5,k);b=score_all(test,r,e,v5,k)
        obj={n:ara_objective(c,n) for n in ['v5_p','rank_p']}
        # Predeclared conservative selection: require improvement >= 0.02.
        use_rank=obj['rank_p']>=obj['v5_p']+.02
        ara_col='rank_p' if use_rank else 'v5_p';b['v6_ara_p']=b[ara_col];c['v6_ara_p']=c[ara_col]
        ec={n:econ_stats(c,n) for n in ['ev_ridge','ev_tree']}
        econ_col=max(ec,key=lambda n:ec[n]['net_per_pick_with_missing_penalty'] if ec[n]['net_per_pick_with_missing_penalty'] is not None else -1)
        # No threshold mining: require positive modeled EV, adequate samples, positive base + stress on calibration.
        gate=econ_stats(c,econ_col,threshold=0.)
        eligible_gate=bool(gate['picks']>=25 and gate['days']>=8 and gate['fills']>=15 and gate['net_per_pick_with_missing_penalty']>0 and gate['stress_net_per_pick_with_missing_penalty']>0)
        b['v6_ev']=b[econ_col];b['research_eligible']=elig(b)
        b['cal_gate_enabled']=eligible_gate
        known=b[elig(b)&(b.filled|b.reason.eq('no_fill'))];filled=known[known.filled]
        pos=known.filled&known.net.gt(0);actual=known.filled.astype(int)
        stats={'train_hits':int(train.loc[train.valid,'ara'].sum()),'cal_hits':int(cal.loc[cal.valid,'ara'].sum()),'rank_pairs':r['pairs'],'ara_cal_objective':obj,'ara_selected':ara_col,'ara_test':{n:met(b,n) for n in ['prior_p','v5_p','rank_p','v6_ara_p']},'ara_delta_top3':paired_top(b,'v5_p','rank_p'),'econ_cal':ec,'econ_selected':econ_col,'econ_cal_positive_gate':gate,'gate_pass_cal':eligible_gate,'econ_test':{n:econ_stats(b,n) for n in ['v5_p','v6_ara_p','v6_ev']},'econ_test_gate':econ_stats(b,'v6_ev',threshold=0.) if eligible_gate else {'picks':0,'status':'ABSTAIN_CALIBRATION_GATE_FAILED'},'diagnostics':{'train_attempts':e['train_attempts'],'train_fills':e['train_fills'],'test_known_attempts':len(known),'test_hypothetical_fills':len(filled),'fill_auc':float(roc_auc_score(actual,known.p_fill_model)),'positive_attempt_ap':float(average_precision_score(pos,known.p_positive_attempt)),'positive_attempt_base':float(pos.mean()),'fill_brier':float(brier_score_loss(actual,known.p_fill_model))}}
        # No trading activation regardless of retrospective results.
        models[k]={'ranker':r,'economic':e,'ara_choice':ara_col,'economic_choice':econ_col,'gate_pass_cal':eligible_gate,'execution_enabled':False}
        metout['checkpoint'][str(k)]=stats;allpred.append(b)
        print(k,ara_col,'Top3 V5/rank/V6',[stats['ara_test'][n]['top']['3']['hits'] for n in ['v5_p','rank_p','v6_ara_p']],'econ',econ_col,'calgate',eligible_gate,'net test',stats['econ_test']['v6_ev'],flush=True)
    return models,metout,pd.concat(allpred)
def main():
    df=build();print('data',len(df),flush=True)
    models,m,p=train(df)
    dump({'models':models,'features':FF,'dates':m['dates'],'scope':'research only','execution_enabled':False},OUT/'v6_models.joblib',compress=3)
    (OUT/'v6_metrics.json').write_text(json.dumps(m,indent=2))
    p.to_csv(OUT/'v6_test_predictions.csv',index=False)
if __name__=='__main__':main()
