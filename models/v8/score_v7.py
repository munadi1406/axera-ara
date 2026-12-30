"""Score user-supplied timestamped opening feature snapshots; no orders.
Historical daily inventory can be read from output_v7/historical_daily_screen.csv.
For a live decision use verified current-session data and the frozen source.
"""
import argparse,json
from datetime import datetime
from zoneinfo import ZoneInfo
import numpy as np,pandas as pd
from joblib import load
from model_v7 import NEW,F7,eligible,pred_intraday
from intraday_v5 import CHECKPOINTS
Z=ZoneInfo('Asia/Makassar')
def validate(q,now):
    # Snapshot timestamps are required and cannot be naive.
    if not {'ticker','checkpoint','source','feed_status','data_timestamp','observed_at','regular_session_verified','tier','distance_cap','tick_pct','vwap_dist',*F7}.issubset(q.columns):
        raise ValueError('Missing snapshot fields')
    if not len(q) or q.ticker.duplicated().any():raise ValueError('Empty or duplicate snapshot')
    if not isinstance(now,datetime) or now.tzinfo is None:raise ValueError('Timezone required')
    now=now.astimezone(Z)
    if now.weekday()>=5:raise ValueError('Weekend')
    if not q.regular_session_verified.map(lambda x: str(x).lower()=='true').all():raise ValueError('Official session/holiday status must be verified before scoring')
    k=int(q.checkpoint.iloc[0])
    if k not in CHECKPOINTS or not q.checkpoint.eq(k).all():raise ValueError('One fixed checkpoint required')
    for _,r in q.iterrows():
        data=datetime.fromisoformat(str(r.data_timestamp));obs=datetime.fromisoformat(str(r.observed_at))
        if data.tzinfo is None or obs.tzinfo is None:raise ValueError('Timezone required')
        data=data.astimezone(Z);obs=obs.astimezone(Z)
        if data.date()!=now.date() or obs.date()!=now.date() or data.hour*60+data.minute!=k or data.second!=0:raise ValueError('Wrong session/candle time')
        if not data<=obs<=now:raise ValueError('Future or inconsistent timestamps')
        if r.feed_status not in ('LIVE_VERIFIED','DELAYED_10MIN'):raise ValueError('Unverified data freshness')
        if not str(r.source).strip() or str(r.source).strip().lower() in ('none','nan'):raise ValueError('Source required')
        minimum=10 if r.feed_status=='DELAYED_10MIN' else 0
        lag=(obs-data).total_seconds()/60
        if lag<minimum or lag>minimum+5 or (now-obs).total_seconds()>300:raise ValueError('Stale or unavailable data')
    return k
def run(q,now):
    k=validate(q,now)
    b=load(NEW/'intraday_v7.joblib')
    m=b['models'][k];q=pred_intraday(m,q)
    q['research_eligible']=eligible(q)
    # No execution approval; holidays/halts/depth and actual source verification external.
    q['research_status']=np.where(q.research_eligible & (q.ev>0)&m['gate_pass'],'WATCH_EXPERIMENTAL','WAIT')
    q['execution_enabled']=False
    return q.sort_values(['ev','ticker'],ascending=[False,True])
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('snapshot');p.add_argument('--output',required=True);a=p.parse_args()
    run(pd.read_csv(a.snapshot),datetime.now(Z)).to_csv(a.output,index=False)
