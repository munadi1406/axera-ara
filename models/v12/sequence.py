import pandas as pd
from daily import R,I
def first(x,r):
    fri=pd.Timestamp(x.target_date).weekday()==4
    times=list(range(600,750 if fri else 780,5))+list(range(900 if fri else 870,1010,5))
    if r.empty:return 'no_data'
    if r.minute.duplicated().any() or r.high.max()>x.y_high or r.low.min()<x.y_low:return 'invalid'
    b=r.set_index('minute')
    for m in times:
        if m not in b.index:return 'gap'
        t=b.loc[m]
        if t.isna().any() or min(t.open,t.high,t.low,t.close)<=0 or not t.low<=min(t.open,t.close)<=max(t.open,t.close)<=t.high or t.volume<0:return 'invalid'
        up=t.high*100>=105*x.close; down=t.low*100<=97*x.close
        if up or down:
            if t.volume==0:return 'zero_volume'
            if up and down:return 'same_bar'
            return 'up_first' if up else 'down_first'
    return 'unresolved'
if __name__=='__main__':
    q=pd.read_csv(R/'predictions.csv')
    b=pd.read_csv(I/'bars.csv')
    d=q[q.selected&q.target_date.le('2026-12-21')&q.up5.eq(1)&q.down3.eq(1)].copy()
    d['first']=[first(x,b[(b.ticker==x.ticker)&(b.target_date==x.target_date)]) for x in d.itertuples()]
    print(d['first'].value_counts())
    d[['ticker','target_date','close','first']].to_csv(R/'sequence.csv',index=False)
