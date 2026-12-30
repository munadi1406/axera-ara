from model import *
from model_v4 import extra_features,predict_prob
from prepare import audit
from rank import F
import lightgbm as lgb
from joblib import load
def rebuild():
    d=pd.read_csv(ROOT/'results/predictions.csv.gz',parse_dates=['date','target_date'])
    raw,dates=get_data()
    a,f=feature(raw,boardmap('board_2026-12-21.json'))
    a,f4=extra_features(a,f)
    for c in ['low','close']:a['next_'+c]=a.groupby('ticker')[c].shift(-1)
    a=attach_labels(a,dates)
    a=a[a.eligible & a.target_date.between('2026-12-22','2026-12-28')].copy()
    a=audit(a)
    a['breakout_strength']=a.ret1*a.clv
    a['compression']=a.range_mean5/a.range_mean20.replace(0,np.nan)
    a['flow_accel']=np.log1p(a.volume_rel5)-np.log1p(a.volume_rel20)
    a['rel_market']=a.ret1-a.market_ret
    a['close_vs_avg']=a.close*a.volume/a.value.replace(0,np.nan)-1
    a['price_progress']=(a.close-a.previous)/(a.cap_today-a.previous).replace(0,np.nan)
    a['flow_close']=np.log1p(a.value_rel20)*(a.clv-.5)
    v3,cols,_=load(OUT/'v3_reference/daily_model.joblib')
    v4=load(OUT/'ara_v4.joblib')
    assert v4['features']==f4 and cols==f
    a['V3']=predict(v3,cols,a).ara_p
    a['V4']=predict_prob(v4['models'],f4,v4['alpha'],v4['cal'],a)
    model=lgb.Booster(model_file=str(ROOT/'results/fold1.txt'))
    assert model.feature_name()==F
    a['V9']=model.predict(a[F].replace([np.inf,-np.inf],np.nan),num_threads=3)
    cols='date target_date ticker tier close V3 V4 V9 hit reason'.split()
    b=pd.concat([d[cols],a[cols]]).sort_values(['target_date','ticker'])
    r=raw[raw.volume.gt(0)&raw.previous.gt(0)&raw.close.gt(0)]
    b['breadth']=b.date.map((r.close>r.previous).groupby(r.date).mean())
    assert b.target_date.nunique()==63
    b.to_csv(ROOT/'panel.csv.gz',index=False,float_format='%.17g')
if __name__=='__main__':rebuild()
