import numpy as np,pandas as pd,lightgbm as lgb,json
from model import OUT,ROOT
from prepare import build
R=ROOT/'results'
R.mkdir(exist_ok=True)
GROUPS={
 'price':'ret1 day_high_ret clv gap upper_shadow range_pct mom5 mom20 high20_dist reversal',
 'limits':'ara_hit ara_close ara_count5 ara_count20 cap_return tick_pct price_progress',
 'liquidity':'log_price log_value log_freq log_med_value20 active20 volume_rel20 frequency_rel5 trade_size foreign_net_ratio',
 'relative':'ret1_rank volume_rel20_rank volatility20_rank mom5_rank log_value_rank rel_market',
 'interaction':'breakout_strength compression flow_accel close_vs_avg flow_close'}
F=' '.join(GROUPS.values()).split()
K=['target_date','ticker']
def train(a,start,cols):
    t=a[(a.target_date<start)&a.reason.eq('ok')].copy()
    assert t.target_date.max()<start and t.date.lt(t.target_date).all() and t.target_date.is_monotonic_increasing
    groups=t.groupby('target_date',sort=False).size().to_numpy()
    params=dict(objective='lambdarank',metric='ndcg',eval_at=[3],lambdarank_truncation_level=6,num_leaves=12,min_data_in_leaf=100,learning_rate=.055,lambda_l2=4,seed=91,deterministic=True,force_col_wise=True,num_threads=3,verbosity=-1)
    print('fit',start,len(t),len(groups),t.hit.sum(),len(cols),flush=True)
    return lgb.train(params,lgb.Dataset(t[cols],label=t.hit,group=groups),num_boost_round=75)
def run(a):
    a[F]=a[F].replace([np.inf,-np.inf],np.nan)
    test=a[a.target_date.between('2026-09-29','2026-12-21')].copy()
    assert not test.duplicated(K).any()
    for name,path in [('V3','v3_reference/validation_predictions.csv'),('V4','v4_validation_predictions.csv')]:
        old=pd.read_csv(OUT/path,parse_dates=['target_date'])
        test=test.merge(old[K+['ara_p']].rename(columns={'ara_p':name}),on=K,how='left',validate='1:1')
        assert len(test)==len(old)==42740 and test[name].notna().all()
    dates=test.target_date.unique()
    assert len(dates)==60
    test['fold']=test.target_date.map({d:i//20+1 for i,d in enumerate(dates)})
    test['V9_walk']=np.nan
    for j in range(3):
        m=train(a,dates[j*20],F)
        sel=test.fold.eq(j+1)
        test.loc[sel,'V9_walk']=m.predict(test.loc[sel,F],num_threads=3)
        m.save_model(str(R/f'fold{j+1}.txt'))
        if j==0:test['V9']=m.predict(test[F],num_threads=3)
    for name,group in GROUPS.items():
        cols=[f for f in F if f not in group.split()]
        test['without_'+name]=train(a,dates[0],cols).predict(test[cols],num_threads=3)
    test.to_pickle(ROOT/'test.pkl')
    test[K+['date','tier','close','cap_next','cap_alt','next_high','next_volume','reason','hit','fold','V3','V4','V9','V9_walk']+[c for c in test if c.startswith('without_')]].to_csv(R/'predictions.csv.gz',index=False)
    print('finished',flush=True)
if __name__=='__main__':
    import sys
    run(pd.read_pickle(ROOT/'tmp.pkl') if '--cache' in sys.argv else build())
