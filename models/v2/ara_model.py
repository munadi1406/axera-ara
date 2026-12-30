"""Axera ARA probability research model. No order execution. Uses lagged official IDX daily data."""
import argparse, glob, json, os, warnings
import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import average_precision_score, roc_auc_score, brier_score_loss, log_loss
from joblib import dump,load
warnings.filterwarnings("ignore",category=RuntimeWarning)
COLS=['ticker','previous','open','high','low','close','volume','value','frequency','foreign_sell','foreign_buy','remarks']
STANDARD={'Utama','Pengembangan','Ekonomi Baru'}
def tick(x):return np.select([x<200,x<500,x<2000,x<5000],[1,2,5,10],default=25)
def limit(p):
    rate=np.where(p<=200,.35,np.where(p<=5000,.25,.20));raw=p*(1+rate);f=tick(raw);return np.floor((raw+1e-7)/f)*f
def load_rows(data_dir,board_file):
    bs=json.load(open(board_file));boards={x['Code']:x['ListingBoard'] for x in bs['data']}
    frames=[]
    for path in sorted(glob.glob(os.path.join(data_dir,'*.json'))):
        day=os.path.basename(path)[:10]
        rows=json.load(open(path))
        if isinstance(rows,dict):
            rows=[[x.get(k) for k in ['StockCode','Previous','OpenPrice','High','Low','Close','Volume','Value','Frequency','ForeignSell','ForeignBuy','Remarks']] for x in rows['data']]
        frame=pd.DataFrame(rows,columns=COLS);frame['date']=day;frames.append(frame)
    a=pd.concat(frames,ignore_index=True)
    a['board']=a.ticker.map(boards);a=a[a.board.isin(STANDARD)].copy()
    a['date']=pd.to_datetime(a.date)
    return a.sort_values(['ticker','date']).reset_index(drop=True),boards
def features(a):
    a=a.copy();g=a.groupby('ticker',sort=False)
    a['ret1']=a.close/a.previous-1; a['day_high_ret']=a.high/a.previous-1
    a['range_pct']=(a.high-a.low)/a.previous
    a['clv']=((a.close-a.low)/(a.high-a.low)).where(a.high>a.low,.5)
    a['gap']=a.open/a.previous-1
    a['ara_limit']=limit(a.previous.to_numpy())
    a['ara_hit']=((a.previous>=50)&(a.volume>0)&(a.high==a.ara_limit)).astype(float)
    a['ara_close']=((a.previous>=50)&(a.volume>0)&(a.close==a.ara_limit)).astype(float)
    a['active']=(a.volume>0).astype(float)
    a['log_price']=np.log1p(a.close)
    a['log_value']=np.log1p(a.value)
    a['log_freq']=np.log1p(a.frequency)
    a['foreign_net_ratio']=((a.foreign_buy-a.foreign_sell)/a.volume.replace(0,np.nan)).clip(-1,1)
    a['limit_return_next']=limit(a.close.to_numpy())/a.close-1
    a['board_main']=(a.board=='Utama').astype(float)
    a['board_new_econ']=(a.board=='Ekonomi Baru').astype(float)
    g=a.groupby('ticker',sort=False)
    for k in [2,3,5,10,20]:
        # returns using exchange previous reference, not unadjusted close ratios
        v=1+g.ret1.shift(k-1)
        for lag in range(k-2,-1,-1):v=v*(1+g.ret1.shift(lag))
        a['mom'+str(k)]=v-1
    for k in [5,20]:
        for c in ['volume','value','frequency']:
            a[f'{c}_rel{k}']=a[c]/g[c].transform(lambda x:x.shift(1).rolling(k,min_periods=k).median()).replace(0,np.nan)
        a[f'volatility{k}']=g.ret1.transform(lambda x:x.rolling(k,min_periods=k).std())
        a[f'range_mean{k}']=g.range_pct.transform(lambda x:x.rolling(k,min_periods=k).mean())
        a[f'ara_count{k}']=g.ara_hit.transform(lambda x:x.rolling(k,min_periods=k).sum())
        a[f'green_count{k}']=g.ret1.transform(lambda x:(x>0).rolling(k,min_periods=k).sum())
    a['ma20_dist']=a.close/g.close.transform(lambda x:x.rolling(20,min_periods=20).mean())-1
    a['high20_dist']=a.close/g.high.transform(lambda x:x.rolling(20,min_periods=20).max())-1
    a['active20']=g.active.transform(lambda x:x.rolling(20,min_periods=20).sum())
    a['med_value20']=g.value.transform(lambda x:x.shift(1).rolling(20,min_periods=20).median())
    a['log_med_value20']=np.log1p(a.med_value20)
    a['lag1_ret']=g.ret1.shift(1);a['lag2_ret']=g.ret1.shift(2)
    active_rows=a[(a.volume>0)&(a.previous>=50)]
    market=active_rows.groupby('date').agg(market_ara_count=('ara_hit','sum'),market_median_return=('ret1','median'),market_breadth=('ret1',lambda x:(x>0).mean()),market_value=('value','sum'))
    market.market_value=np.log1p(market.market_value)
    a=a.join(market,on='date')
    g=a.groupby('ticker',sort=False)
    a['next_date']=g.date.shift(-1);a['next_previous']=g.previous.shift(-1);a['next_high']=g.high.shift(-1);a['next_volume']=g.volume.shift(-1);a['next_limit']=limit(a.next_previous.to_numpy())
    # include zero-turnover following sessions as misses; exclude changed reference prices and impossible caps
    a['label']=((a.next_high==a.next_limit)&(a.next_volume>0)).astype(float)
    next_dates=dict(zip(sorted(a.date.unique())[:-1],sorted(a.date.unique())[1:]))
    a['valid_label']=(a.next_date==a.date.map(next_dates))&(a.next_previous==a.close)&(a.next_previous>=50)&((a.next_high<=a.next_limit)|(a.next_volume==0))
    a['eligible']=(a.close>=50)&(a.volume>0)&(a.active20>=15)&(a.med_value20>=2.5e8)&(a.previous>=50)&(a.high<=a.ara_limit)&(a.close>0)&(a.open>0)
    fs=['ret1','day_high_ret','range_pct','clv','gap','ara_hit','ara_close','log_price','log_value','log_freq','foreign_net_ratio','limit_return_next','board_main','board_new_econ','mom2','mom3','mom5','mom10','mom20','ma20_dist','high20_dist','log_med_value20','lag1_ret','lag2_ret','market_ara_count','market_median_return','market_breadth','market_value']
    for k in [5,20]:fs.extend([f'{c}_rel{k}' for c in ['volume','value','frequency']]+[f'volatility{k}',f'range_mean{k}',f'ara_count{k}',f'green_count{k}'])
    a[fs]=a[fs].replace([np.inf,-np.inf],np.nan)
    return a,fs
def calibrate(p,c):return c.predict_proba(np.log(np.clip(p,1e-6,1-1e-6)/(1-np.clip(p,1e-6,1-1e-6))).reshape(-1,1))[:,1]
def score(m,c,X):return calibrate(m.predict_proba(X)[:,1],c)
def top_metrics(frame,p,col='prob'):
    f=frame[['next_date','ticker','label']].copy();f[col]=p
    f=f.sort_values(['next_date',col],ascending=[True,False])
    result={}
    for k in [1,3,5,10,20]:
        top=f.groupby('next_date').head(k);hits=int(top.label.sum())
        result[str(k)]={'precision':hits/len(top),'hits':hits,'picks':len(top),'days_with_hit':int(top.groupby('next_date').label.max().sum()),'days':int(top.next_date.nunique())}
    return result
def main():
    ap=argparse.ArgumentParser();ap.add_argument('--data-dir',required=True);ap.add_argument('--board-file',required=True);ap.add_argument('--output',required=True);ap.add_argument('--predict-only',action='store_true');args=ap.parse_args();os.makedirs(args.output,exist_ok=True)
    a,boards=load_rows(args.data_dir,args.board_file);a,fs=features(a)
    dates=sorted(a.date.unique());last=pd.Timestamp(dates[-1])
    if args.predict_only:
        b=load(os.path.join(args.output,'model.joblib'));m,c=b['model'],b['calibrator'];assert fs==b['features'];metrics={}
    else:
        # Split by target session; no random mixing.
        train_end=pd.Timestamp(dates[-101]);cal_end=pd.Timestamp(dates[-61])
        x=a[a.eligible&a.valid_label].copy()
        train=x[x.next_date<=train_end];cal=x[(x.next_date>train_end)&(x.next_date<=cal_end)];test=x[x.next_date>cal_end]
        print('SPLIT',[(str(z.next_date.min().date()),str(z.next_date.max().date()),len(z),int(z.label.sum())) for z in [train,cal,test]],flush=True)
        m=HistGradientBoostingClassifier(max_iter=110,max_leaf_nodes=15,min_samples_leaf=120,learning_rate=.08,l2_regularization=4,early_stopping=False,random_state=42)
        m.fit(train[fs],train.label)
        raw=m.predict_proba(cal[fs])[:,1];logit=np.log(np.clip(raw,1e-6,1-1e-6)/(1-np.clip(raw,1e-6,1-1e-6))).reshape(-1,1)
        c=LogisticRegression(C=10,random_state=42).fit(logit,cal.label)
        p=score(m,c,test[fs]);yb=test.label.to_numpy()
        baseline=test.ret1.fillna(0).to_numpy()
        metrics={'dates_loaded':len(dates),'first_date':str(pd.Timestamp(dates[0]).date()),'last_date':str(last.date()),'train_n':len(train),'train_positives':int(train.label.sum()),'train_target_end':str(train_end.date()),'cal_n':len(cal),'cal_positives':int(cal.label.sum()),'cal_target_end':str(cal_end.date()),'test_n':len(test),'test_positives':int(yb.sum()),'test_target_start':str(test.next_date.min().date()),'test_target_end':str(test.next_date.max().date()),'test_base_rate':float(yb.mean()),'average_precision':float(average_precision_score(yb,p)),'roc_auc':float(roc_auc_score(yb,p)),'brier':float(brier_score_loss(yb,p)),'brier_naive':float(brier_score_loss(yb,np.repeat(cal.label.mean(),len(yb)))),'top':top_metrics(test,p),'baseline_top':top_metrics(test,baseline),'features':fs}
        # bins: empirical calibration of top predictions, not confidence intervals
        edges=[0,.01,.025,.05,.1,.2,.4,1.01]; bins=[]
        for lo,hi in zip(edges[:-1],edges[1:]):
            mask=(p>=lo)&(p<hi)
            if mask.any():bins.append({'lo':lo,'hi':hi,'n':int(mask.sum()),'predicted':float(p[mask].mean()),'observed':float(yb[mask].mean())})
        metrics['calibration_bins']=bins
        dump({'model':m,'calibrator':c,'features':fs,'train_end':str(train_end.date()),'cal_end':str(cal_end.date())},os.path.join(args.output,'model.joblib'),compress=3)
        json.dump(metrics,open(os.path.join(args.output,'metrics.json'),'w'),indent=2)
        print('METRICS',json.dumps({k:v for k,v in metrics.items() if k!='features'}),flush=True)
    now=a[(a.date==last)&a.eligible].copy();now['model_probability']=score(m,c,now[fs]);now['next_ara_estimate']=limit(now.close.to_numpy());now['today_ara_hit']=now.ara_hit
    now=now.sort_values('model_probability',ascending=False)
    cols=['ticker','board','close','next_ara_estimate','model_probability','ret1','volume_rel20','value','frequency','ara_hit','ara_count5','mom5','high20_dist']
    now[cols].to_csv(os.path.join(args.output,'ranked_predictions.csv'),index=False)
    print('CURRENT ELIGIBLE',len(now),flush=True);print(now[cols].head(20).to_string(index=False),flush=True)
if __name__=='__main__':main()
