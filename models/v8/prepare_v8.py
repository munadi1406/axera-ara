"""Construct V8 inputs from authorized, same-checkpoint chart snapshots and frozen V4 priors.
Metadata (official session & feed latency) must be independently verified by operator.
No data downloads, broker access, or automatic execution here.
"""
import argparse,json
from pathlib import Path
from datetime import datetime
import numpy as np,pandas as pd
from score_v6 import prior_for,Z
from intraday_v5 import read_bars,make_features,window_vol,CHECKPOINTS
from model_v8 import ROOT,DATA,BARS,conservative_cap,path_features
from score_v7 import validate
def prepare(paths,day,k,now,source,feed,calendar_verified):
    if not calendar_verified:raise ValueError('Official trading date must be verified')
    if now.tzinfo is None or now.astimezone(Z).date().isoformat()!=day:raise ValueError('Current date required')
    now=now.astimezone(Z);stamp=now.replace(hour=k//60,minute=k%60,second=0,microsecond=0)
    prior,manifest=prior_for(day)
    if datetime.fromisoformat(manifest['created_at_wita']).astimezone(Z)>=stamp:raise ValueError('Prior not frozen before checkpoint')
    old={};extra={}
    for p in (DATA/'bars').glob('*.json'):old[p.name.split('_')[1]]=p
    for p in BARS.glob('*.json'):extra[p.name.split('_')[1]]=p
    out=[];seen=set();skip=[]
    for p in paths:
        t=None
        try:
            meta,ds=read_bars(json.loads(p.read_text()));t=meta['symbol'].split('.')[0]
            if t in seen:raise ValueError('Duplicate ticker')
            seen.add(t);pr=prior.loc[t]
            if not str(pr.status).startswith('SCORED'):raise ValueError('Unscored daily prior')
            ref=meta.get('regularMarketPreviousClose',meta.get('previousClose'))
            if ref is None or float(ref)!=pr.close:raise ValueError('Price reference mismatch')
            quote=datetime.fromtimestamp(meta['regularMarketTime'],Z)
            lag=0 if feed=='LIVE_VERIFIED' else 10
            if not stamp<=quote<=now or (now-quote).total_seconds()>(lag+5)*60:raise ValueError('Stale or inconsistent quote metadata')
            if feed=='LIVE_VERIFIED' and meta.get('exchangeDataDelayedBy',0) not in (0,None):raise ValueError('Delayed vendor metadata')
            hist={}
            for f in [old.get(t),extra.get(t),p]:
                if f is None:continue
                _,bars=read_bars(json.loads(f.read_text()))
                for d,r in bars.items():
                    v=window_vol(r,k)
                    if d<day and v is not None and v>0:hist[d]=v
            r=ds.get(day,{})
            x=make_features(r,k,float(ref),conservative_cap(ref),float(pr.v3_ara_p),float(pr.v4_ara_p),float(pr.ret1),np.log1p(float(pr.value)),[hist[d] for d in sorted(hist)])
            if x is None:raise ValueError('Missing opening bar, no volume or already ARA')
            x.update(path_features(r,k,x));x.update(cost_floor=.004+2*x['tick_pct'],ticker=t,tier=pr.tier,checkpoint=k,source=source,feed_status=feed,data_timestamp=stamp.isoformat(),observed_at=now.isoformat(),regular_session_verified=True)
            out.append(x)
        except (KeyError,ValueError,TypeError,IndexError) as e:skip.append(dict(ticker=t,file=p.name,reason=str(e)))
    q=pd.DataFrame(out)
    if len(q):validate(q,now)
    return q,pd.DataFrame(skip)
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--snapshots',type=Path,required=True);p.add_argument('--checkpoint',type=int,choices=CHECKPOINTS,required=True);p.add_argument('--source',required=True);p.add_argument('--feed-status',choices=['LIVE_VERIFIED','DELAYED_10MIN'],required=True);p.add_argument('--calendar-verified',action='store_true');p.add_argument('--output',type=Path,required=True);a=p.parse_args()
    now=datetime.now(Z);q,skip=prepare(sorted(a.snapshots.glob('*.json')),now.date().isoformat(),a.checkpoint,now,a.source,a.feed_status,a.calendar_verified)
    q.to_csv(a.output,index=False);skip.to_csv(a.output.with_suffix('.skipped.csv'),index=False);print('candidates',len(q),'skipped',len(skip))
