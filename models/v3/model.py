"""AXERA V3 daily ARA research. Run from folder containing data/. Never sends orders."""
from pathlib import Path
import json, argparse
import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import roc_auc_score, average_precision_score, brier_score_loss
from joblib import dump, load
ROOT=Path(__file__).resolve().parent; DATA=ROOT/'data'; OUT=ROOT/'output'
COLS=['ticker','previous','open','high','low','close','volume','value','frequency','foreign_sell','foreign_buy','remarks']
REG={'Utama','Pengembangan','Ekonomi Baru'}; SPECIAL={'Akselerasi','Pemantauan Khusus'}
TASKS=['up5','up10','up15','ara']; CUTOFF=pd.Timestamp('2026-12-21')
def tick(x):
    return np.select([x<200,x<500,x<2000,x<5000],[1,2,5,10],default=25)
def cap(p, special=False):
    p=np.asarray(p,dtype=float); special=np.asarray(special)
    raw=np.where(p<=10,p+1,p*(1+np.where(special,.10,np.where(p<=200,.35,np.where(p<=5000,.25,.20)))))
    t=tick(raw)
    return np.where(p>0,np.floor((raw+1e-7)/t)*t,np.nan)
def boardmap(fname):
    return {x['Code']:x['ListingBoard'] for x in json.load(open(DATA/fname))['data']}
def get_data():
    paths=sorted((DATA/'daily').glob('*.json')); dates=[p.stem for p in paths]
    assert dates==json.load(open(DATA/'sessions.json')), 'calendar mismatch'
    frames=[]
    for p in paths:
        a=pd.DataFrame(json.load(open(p)),columns=COLS); a['date']=pd.Timestamp(p.stem);frames.append(a)
    a=pd.concat(frames,ignore_index=True).sort_values(['ticker','date']).reset_index(drop=True)
    assert not a.duplicated(['ticker','date']).any()
    for x in COLS[1:-1]:a[x]=pd.to_numeric(a[x],errors='coerce')
    return a, list(pd.to_datetime(dates))
def feature(a, boards):
    a=a.copy()
    a['board']=a.ticker.map(boards).fillna('UNKNOWN')
    p=a.previous.where(a.previous>0);c=a.close.where(a.close>0)
    a['ret1']=c/p-1; a['day_high_ret']=a.high/p-1
    a['range_pct']=(a.high-a.low)/p
    a['clv']=((a.close-a.low)/(a.high-a.low)).where(a.high>a.low,.5)
    a['gap']=a.open.where(a.open>0)/p-1
    a['cap_today']=cap(a.previous.to_numpy(),a.board.isin(SPECIAL).to_numpy())
    a['cap_next']=cap(a.close.to_numpy(),a.board.isin(SPECIAL).to_numpy())
    a['ara_hit']=((a.high==a.cap_today)&(a.volume>0)).astype(float)
    a['ara_close']=((a.close==a.cap_today)&(a.volume>0)).astype(float)
    a['active']=(a.volume>0).astype(float)
    a['log_price']=np.log1p(c)
    a['log_value']=np.log1p(a.value.clip(lower=0))
    a['log_freq']=np.log1p(a.frequency.clip(lower=0))
    a['trade_size']=np.log1p(a.value/a.frequency.clip(lower=1))
    a['foreign_net_ratio']=((a.foreign_buy-a.foreign_sell)/a.volume.replace(0,np.nan)).clip(-1,1)
    a['board_main']=(a.board=='Utama').astype(float);a['board_new_econ']=(a.board=='Ekonomi Baru').astype(float)
    a['cap_return']=a.cap_next/c-1
    a['upper_shadow']=a.day_high_ret-a.ret1
    a['tick_pct']=tick(c)/c
    g=a.groupby('ticker',sort=False)
    a['history']=g.cumcount()+1
    a['lag1_ret']=g.ret1.shift(1);a['lag2_ret']=g.ret1.shift(2)
    a['reversal']=a.ret1-a.lag1_ret
    for k in [3,5,10,20]:
        v=1+g.ret1.shift(k-1)
        for lag in range(k-2,-1,-1):v=v*(1+g.ret1.shift(lag))
        a['mom'+str(k)]=v-1
    for k in [5,20]:
        for col in ['volume','value','frequency']:
            med=g[col].transform(lambda x:x.shift(1).rolling(k,min_periods=max(3,k//2)).median())
            a[f'{col}_rel{k}']=a[col]/med.replace(0,np.nan)
        a[f'volatility{k}']=g.ret1.transform(lambda x:x.rolling(k,min_periods=max(3,k//2)).std())
        a[f'range_mean{k}']=g.range_pct.transform(lambda x:x.rolling(k,min_periods=max(3,k//2)).mean())
        a[f'ara_count{k}']=g.ara_hit.transform(lambda x:x.rolling(k,min_periods=max(3,k//2)).sum())
        a[f'green_count{k}']=g.ret1.transform(lambda x:(x>0).rolling(k,min_periods=max(3,k//2)).sum())
    a['ma20_dist']=c/g.close.transform(lambda x:x.rolling(20,min_periods=10).mean())-1
    a['high20_dist']=c/g.high.transform(lambda x:x.rolling(20,min_periods=10).max())-1
    a['active20']=g.active.transform(lambda x:x.rolling(20,min_periods=5).sum())
    a['med_value20']=g.value.transform(lambda x:x.shift(1).rolling(20,min_periods=5).median())
    a['log_med_value20']=np.log1p(a.med_value20.clip(lower=0))
    a['tier']=np.select([(a.med_value20>=250e6)&(a.active20>=15),(a.med_value20>=50e6)&(a.active20>=10)],['LIQUID','MID'],default='THIN')
    a['liq_code']=a.tier.map({'THIN':0,'MID':1,'LIQUID':2}).astype(float)
    ar=a[a.board.isin(REG)&(a.volume>0)&(a.previous>=50)]
    market=ar.groupby('date').agg(market_ara_count=('ara_hit','sum'),market_ret=('ret1','median'),market_breadth=('ret1',lambda x:(x>0).mean()),market_value=('value','sum'))
    market.market_value=np.log1p(market.market_value)
    a=a.join(market,on='date')
    F=['ret1','day_high_ret','range_pct','clv','gap','ara_hit','ara_close','log_price','log_value','log_freq','trade_size','foreign_net_ratio','board_main','board_new_econ','cap_return','upper_shadow','tick_pct','lag1_ret','lag2_ret','reversal','mom3','mom5','mom10','mom20','ma20_dist','high20_dist','active20','log_med_value20','liq_code','market_ara_count','market_ret','market_breadth','market_value']
    for k in [5,20]:F += [f'{col}_rel{k}' for col in ['volume','value','frequency']]+[f'volatility{k}',f'range_mean{k}',f'ara_count{k}',f'green_count{k}']
    for k in ['ret1','volume_rel20','volatility20','log_value','mom5']:
        a[k+'_rank']=a.groupby('date')[k].rank(pct=True);F.append(k+'_rank')
    a[F]=a[F].replace([np.inf,-np.inf],np.nan).astype('float32')
    # Only point-in-time inputs determine candidate inclusion. No outcome availability filter here.
    a['eligible']=a.board.isin(REG)&(a.previous>=50)&(a.close>=50)&(a.history>=6)&(a.volume>0)&(a.high<=a.cap_today)&(a.high>=a.close)&(a.low<=a.close)&(a.low>0)
    return a,F
def attach_labels(a, dates):
    a=a.copy();g=a.groupby('ticker',sort=False)
    for x in ['date','previous','high','volume']:a['next_'+x]=g[x].shift(-1)
    nxt=dict(zip(dates[:-1],dates[1:]));a['target_date']=a.date.map(nxt)
    a['valid']=a.next_date.eq(a.target_date)&a.next_previous.eq(a.close)&a.next_volume.notna()&((a.next_high<=a.cap_next)|(a.next_volume==0))
    a['ara']=((a.next_high==a.cap_next)&(a.next_volume>0)).astype('int8')
    for k in [5,10,15]:a['up'+str(k)]=((a.next_high*100>=a.close*(100+k))&(a.next_volume>0)).astype('int8')
    return a
def logits(p):p=np.clip(p,1e-7,1-1e-7);return np.log(p/(1-p))
def cal_x(p,a):return np.column_stack([logits(p),a.liq_code.to_numpy()])
def fit_task(t,c,F,y):
    # Natural base rate, early stopping disabled to avoid random future leakage.
    m=HistGradientBoostingClassifier(max_iter=95,learning_rate=.075,max_leaf_nodes=23,min_samples_leaf=100,l2_regularization=4,early_stopping=False,random_state=42,max_bins=127)
    m.fit(t[F],t[y])
    cal=LogisticRegression(C=3,max_iter=500).fit(cal_x(m.predict_proba(c[F])[:,1],c),c[y])
    return m,cal
def fit_set(t,c,F):
    print('train',len(t),'cal',len(c),'ARA',int(t.ara.sum()),int(c.ara.sum()),flush=True)
    models={}
    for y in TASKS:
        print('fit',y,flush=True);models[y]=fit_task(t,c,F,y)
    return models
def predict(models,F,a):
    a=a.copy()
    x=a[F]; raw=[]
    for y in TASKS:
        m,c=models[y];raw.append(c.predict_proba(cal_x(m.predict_proba(x)[:,1],a))[:,1])
    p=np.minimum.accumulate(np.column_stack(raw),axis=1)
    for k,y in enumerate(TASKS):a[y+'_p']=p[:,k]
    return a
def evaluate(a,y,col=None):
    col=col or y+'_p';v=a[a.valid];p=v[col]
    d={'n_candidates':int(len(a)),'n_valid':int(len(v)),'hits':int(v[y].sum()),'base_rate':float(v[y].mean()),'auc':float(roc_auc_score(v[y],p)) if v[y].nunique()>1 else None,'ap':float(average_precision_score(v[y],p)) if v[y].sum()>0 else None,'brier':float(brier_score_loss(v[y],p)),'top':{}}
    for k in [1,3,5,10,20]:
        q=a.sort_values(['target_date',col,'ticker'],ascending=[True,False,True]).groupby('target_date').head(k)
        h=int((q[y].astype(bool)&q.valid).sum());n=int(len(q));dayhit=int(q.assign(hit=q[y].astype(bool)&q.valid).groupby('target_date').hit.any().sum())
        d['top'][str(k)]={'picks':n,'verified':int(q.valid.sum()),'hits':h,'precision_conservative':h/n,'recall_valid':h/int(v[y].sum()) if v[y].sum() else None,'days_with_hit':dayhit,'days':int(q.target_date.nunique())}
    return d
def show_inventory(latest,models,F,boards_current):
    # New board changes are watch-only until board-history validation.
    a=latest.copy();a['eligible_model']=a.eligible
    a['status']='WATCH_UNVALIDATED'
    a.loc[a.board.isin(REG)&((a.close<50)|(a.previous<50)),'status']='WATCH_LOW_PRICE_REGIME'
    a.loc[a.board.isin(SPECIAL),'status']='WATCH_SPECIAL_BOARD'
    a.loc[~a.board.isin(REG|SPECIAL),'status']='WATCH_UNKNOWN_BOARD'
    changed=a['board_old'].ne(a.board)
    a.loc[changed & a.board.isin(REG),'status']='WATCH_BOARD_CHANGED'
    a.loc[a.volume<=0,'status']='WAIT_NO_TRADE'
    a.loc[a.eligible & ~changed,'status']='SCORED'
    ok=a.status=='SCORED';a.loc[ok,'status']='SCORED_'+a.loc[ok,'tier']
    for y in TASKS:a[y+'_p']=np.nan
    pr=predict(models,F,a[ok]);a.loc[pr.index,[y+'_p' for y in TASKS]]=pr[[y+'_p' for y in TASKS]]
    a.loc[~a.board.isin(REG|SPECIAL),'cap_next']=np.nan
    cols=['date','ticker','board','board_old','close','cap_next','status','tier','history','med_value20','active20','ret1','volume_rel20','value','frequency','ara_p','up5_p','up10_p','up15_p']
    a=a[cols]
    # Stock profile exists but missing summary: explicitly accounted, no prediction.
    missing=set(boards_current)-set(a.ticker)
    if missing:
        b=pd.DataFrame({'date':a.date.max(),'ticker':sorted(missing),'board':[boards_current[t] for t in sorted(missing)],'status':'WAIT_NO_SUMMARY'})
        a=pd.concat([a,b],ignore_index=True)
    return a.sort_values(['ara_p','ticker'],ascending=[False,True],na_position='last')
def main():
    OUT.mkdir(exist_ok=True)
    parser=argparse.ArgumentParser();parser.add_argument('--score-only',action='store_true');args=parser.parse_args()
    raw, dates=get_data(); old=boardmap('board_2026-12-21.json');current=boardmap('board_2026-12-28.json')
    a,F=feature(raw,old);a=attach_labels(a,dates)
    model_path=OUT/'daily_model.joblib'
    if args.score_only:
        models,features,cutoff=load(model_path);assert features==F
    else:
        prior=[x for x in dates if x<=CUTOFF];test_start=prior[-60];cal_start=prior[-120];prod_cal=prior[-60]
        eligible=a[a.eligible & a.target_date.notna()].copy()
        t=eligible[eligible.valid & (eligible.target_date<cal_start)]
        cal=eligible[eligible.valid & (eligible.target_date>=cal_start)&(eligible.target_date<test_start)]
        test=eligible[(eligible.target_date>=test_start)&(eligible.target_date<=CUTOFF)]
        models=fit_set(t,cal,F)
        q=predict(models,F,test)
        ref=pd.read_csv(DATA/'v2_oos.csv',parse_dates=['next_date']).rename(columns={'next_date':'target_date','ara_p':'v2_p','ara':'v2_label'})
        shared=q.merge(ref[['target_date','ticker','v2_p','v2_label']],on=['target_date','ticker'])
        # Same labels/rows and same dates for direct comparison.
        shared=shared[shared.valid & shared.ara.eq(shared.v2_label)]
        summary={'data_sessions':len(dates),'historical_sessions':len(prior),'test_dates':[str(test_start.date()),str(CUTOFF.date())],'n_features':len(F),'validation':{y:evaluate(q,y) for y in TASKS},'v2_common':{'v2':evaluate(shared,'ara','v2_p'),'v3':evaluate(shared,'ara')},'liquidity':{k:evaluate(z,'ara') for k,z in q.groupby('tier')},'calibration_bins':[]}
        for _,b in q[q.valid].groupby(pd.cut(q.loc[q.valid,'ara_p'],[0,.01,.025,.05,.1,.2,1]),observed=True):summary['calibration_bins'].append({'n':len(b),'pred':float(b.ara_p.mean()),'actual':float(b.ara.mean())})
        q[['target_date','ticker','tier','close','cap_next','valid',*TASKS,*[y+'_p' for y in TASKS]]].to_csv(OUT/'validation_predictions.csv',index=False)
        json.dump(summary,open(OUT/'metrics.json','w'),indent=2)
        print('validation',summary['validation']['ara']['top']['10'],flush=True)
        t=eligible[eligible.valid & (eligible.target_date<prod_cal)]
        cal=eligible[eligible.valid & (eligible.target_date>=prod_cal)&(eligible.target_date<=CUTOFF)]
        models=fit_set(t,cal,F)
        # Freeze before any 22/23/28 target labels are used. V3 design had already inspected Dec22 failure; 22 is diagnostic only.
        dump((models,F,str(CUTOFF.date())),model_path,compress=3)
        hold=eligible[eligible.target_date>CUTOFF];h=predict(models,F,hold)
        summary['holdout_22_diagnostic']={y:evaluate(h[h.target_date==pd.Timestamp('2026-12-22')],y) for y in TASKS}
        fresh=h[h.target_date>pd.Timestamp('2026-12-22')]
        summary['holdout_23_28_retrospective']={y:evaluate(fresh,y) for y in TASKS}
        # Count each ARA event in the common board snapshot universe and whether it was eligible as of signal.
        all_reg=a[a.board.isin(REG)&(a.previous>=50)&(a.volume>0)&(a.high==a.cap_today)&(a.date>CUTOFF)][['date','ticker','high','cap_today']]
        info=h[['target_date','ticker','ara_p','tier','valid']].rename(columns={'target_date':'date'})
        hits=all_reg.merge(info,on=['date','ticker'],how='left');hits.to_csv(OUT/'holdout_actual_ara.csv',index=False)
        h[['target_date','ticker','tier','close','cap_next','valid',*TASKS,*[y+'_p' for y in TASKS]]].to_csv(OUT/'holdout_predictions.csv',index=False)
        json.dump(summary,open(OUT/'metrics.json','w'),indent=2)
        print('fresh',summary['holdout_23_28_retrospective']['ara']['top']['10'],flush=True)
    # Recompute board-aware current inventory; history used only through latest completed session.
    b,F2=feature(raw,current);assert F==F2
    latest=b[b.date==dates[-1]].copy();latest['board_old']=latest.ticker.map(old).fillna('UNKNOWN')
    inv=show_inventory(latest,models,F,current)
    inv.to_csv(OUT/'screen_latest.csv',index=False)
    inv[inv.status=='SCORED_LIQUID'].head(25).to_csv(OUT/'shortlist_liquid.csv',index=False)
    inv[inv.status.str.startswith('SCORED')].head(25).to_csv(OUT/'shortlist_broad.csv',index=False)
    print('coverage',inv.status.value_counts().to_dict(),flush=True)
if __name__=='__main__':main()
