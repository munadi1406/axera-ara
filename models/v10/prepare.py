import numpy as np, pandas as pd
from model import get_data,feature,boardmap,attach_labels,tick,ROOT,OUT
def audit(a):
    p=a.close.to_numpy()
    t=tick(p)
    alt=p*np.where(p<=200,135,np.where(p<=5000,125,120))//(100*t)*t
    h=a.next_high
    bad=(~a.next_date.eq(a.target_date)|~a.next_previous.eq(a.close)|~a.next_volume.gt(0)|~h.gt(0)|~a.next_low.gt(0)|~a.next_close.between(a.next_low,h))
    ambiguous=(alt!=a.cap_next)&(h>=np.minimum(alt,a.cap_next))
    a['cap_alt']=alt
    a['reason']=np.select([bad,h>np.maximum(alt,a.cap_next),ambiguous],['reference_or_missing','above_cap','rounding'],default='ok')
    a['hit']=(a.reason.eq('ok')&h.eq(a.cap_next)).astype(int)
    return a
def build():
    raw,dates=get_data()
    a,_=feature(raw,boardmap('board_2026-12-21.json'))
    for c in ['low','close']:a['next_'+c]=a.groupby('ticker')[c].shift(-1)
    a=attach_labels(a,dates)
    a=a[a.eligible & a.target_date.between('2024-01-01','2026-12-21')].copy()
    a=audit(a)
    a['breakout_strength']=a.ret1*a.clv
    a['compression']=a.range_mean5/a.range_mean20.replace(0,np.nan)
    a['flow_accel']=np.log1p(a.volume_rel5)-np.log1p(a.volume_rel20)
    a['rel_market']=a.ret1-a.market_ret
    a['close_vs_avg']=a.close*a.volume/a.value.replace(0,np.nan)-1
    a['price_progress']=(a.close-a.previous)/(a.cap_today-a.previous).replace(0,np.nan)
    a['flow_close']=np.log1p(a.value_rel20)*(a.clv-.5)
    return a.sort_values(['target_date','ticker']).reset_index(drop=True)
if __name__=='__main__':
    a=build()
    print(a.groupby('reason').size(),flush=True)
    a.to_pickle(ROOT/'tmp.pkl')
