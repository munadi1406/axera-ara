"""Research score for one externally verified same-checkpoint feature batch (>=100 candidates)."""
import argparse
from datetime import datetime
import pandas as pd,numpy as np
from joblib import load
from score_v7 import validate,Z
from model_v8 import NEW,ROOT,OUT,PATH_F,enrich_cross,predictions,eligible,conservative_cap
def run(q,now):
    k=validate(q,now)
    if not {*PATH_F,'reference','signal_price','cap'}.issubset(q.columns):raise ValueError('Missing V8 path/cap features')
    # A cross-sectional model must not be evaluated on a few handpicked stocks.
    if len(q)<100:raise ValueError('Insufficient same-checkpoint cross-section; use legacy single-ticker research instead')
    if q.source.nunique()!=1 or q.feed_status.nunique()!=1:raise ValueError('Inconsistent source or latency cohort')
    if q.reference.lt(50).any() or not q.cap.eq(q.reference.map(conservative_cap)).all():raise ValueError('Incorrect conservative price reference/cap')
    q=q.copy();q['day']=now.astimezone(Z).date().isoformat();q=enrich_cross(q)
    m=load(NEW/'v8_models.joblib')['models'][k];v5=load(OUT/'intraday_v5.joblib');v7=load(ROOT/'output_v7'/'intraday_v7.joblib')
    q=predictions(m,q,v5,v7,k);q['research_eligible']=eligible(q)
    q['research_status']=np.where(q.research_eligible,'WATCH_RESEARCH_ONLY','WAIT_LIQUIDITY_OR_HEADROOM')
    # No V8 promotion; no actual book evidence or validated positive execution expected value.
    q['execution_enabled']=False;q['ara_champion']=q.v5_ara;q['gate_pass_calibration']=m['gate_pass']
    return q.sort_values(['v5_ara','ticker'],ascending=[False,True])
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('snapshot');p.add_argument('--output',required=True);a=p.parse_args()
    run(pd.read_csv(a.snapshot),datetime.now(Z)).to_csv(a.output,index=False)
