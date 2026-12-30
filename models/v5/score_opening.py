"""Experimental opening-window scorer. Only supplied snapshots, never live orders."""
import argparse,json
from pathlib import Path
from datetime import datetime
from zoneinfo import ZoneInfo
import numpy as np,pandas as pd
from joblib import load
from model import DATA,OUT,REG,boardmap,cap,COLS
from intraday import F,tick
Z=ZoneInfo('Asia/Makassar')
def bars_by_day(raw):
    q=raw['chart']['result'][0] if 'chart' in raw else raw
    b=q['indicators']['quote'][0];d={}
    for i,t in enumerate(q['timestamp']):
        dt=datetime.fromtimestamp(t,Z)
        if dt.second or dt.minute%5:continue
        vals=[b[k][i] for k in ['open','high','low','close','volume']]
        if None in vals or min(vals[:4])<=0 or vals[4]<0:continue
        d.setdefault(dt.date().isoformat(),{})[dt.hour*60+dt.minute]=np.asarray(vals)
    return q['meta'],d
def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--snapshots',required=True);p.add_argument('--day',required=True);p.add_argument('--asof',required=True,help='ISO timestamp with WITA timezone offset +08:00');p.add_argument('--max-age-min',type=float,default=5);p.add_argument('--output',required=True);a=p.parse_args()
    asof=datetime.fromisoformat(a.asof)
    assert asof.tzinfo is not None, 'Timezone offset required'
    asof=asof.astimezone(Z)
    assert asof.date().isoformat()==a.day and asof.hour==10 and 20<=asof.minute<=45,'Opening model is for 10.20 WITA only'
    prior=sorted(f for f in (DATA/'daily').glob('*.json') if f.stem<a.day)
    assert prior,'Previous completed session required'
    prev=pd.DataFrame(json.load(open(prior[-1])),columns=COLS).set_index('ticker')
    boards=boardmap('board_2026-12-28.json');seen=set();res=[]
    for f in Path(a.snapshots).glob('*.json'):
        try:
            m,d=bars_by_day(json.load(open(f)));t=m['symbol'].split('.')[0];assert t not in seen;seen.add(t)
            row={'ticker':t,'asof':a.asof,'status':'WAIT'};res.append(row)
            stamp=datetime.fromtimestamp(m['regularMarketTime'],Z);row['quote_time']=stamp.isoformat();row['price']=m.get('regularMarketPrice')
            age=(asof-stamp).total_seconds()/60;row['age_min']=age
            if stamp.date()!=asof.date() or age<0 or age>a.max_age_min or stamp.hour*60+stamp.minute<620:row['status']='WAIT_STALE_OR_INCOMPLETE';continue
            if t not in prev.index or boards.get(t) not in REG:row['status']='WAIT_UNVALIDATED_BOARD';continue
            r=d.get(a.day,{})
            if not all(k in r for k in (600,605,610,615)):row['status']='WAIT_MISSING_CANDLE';continue
            ref=m.get('previousClose',m.get('chartPreviousClose'))
            pr=prev.loc[t]
            if ref is None or ref!=pr.close or ref<50 or pr.previous<=0:row['status']='WAIT_REFERENCE_CHANGE';continue
            ceiling=float(cap(ref));w=np.array([r[k] for k in [605,610,615]]);vol=w[:,4].sum();c=w[-1,3]
            hi=max(w[:,1]);lo=min(w[:,2]);h=max(r[600][1],hi)
            if c<50 or vol<=0 or w[-1,4]<=0 or h>=ceiling:row['status']='WAIT_INVALID_OR_ALREADY_ARA';continue
            # Relative volume from previous completed windows only.
            hist=[]
            for file in (DATA/'bars').glob(f'*_{t}_5m.json'):
                _,dd=bars_by_day(json.load(open(file)));hist.extend([sum(rr[k][4] for k in (605,610,615)) for day,rr in sorted(dd.items()) if day<a.day and all(k in rr for k in (605,610,615))])
            # Include newer historical days available in this snapshot, avoiding overlap by using one source or the other.
            hist2=[sum(rr[k][4] for k in (605,610,615)) for day,rr in sorted(d.items()) if day<a.day and all(k in rr for k in (605,610,615))]
            if len(hist2)>=5:hist=hist2
            med=np.median(hist[-10:]) if len(hist)>=5 else np.nan;vwap=np.average(w[:,1:4].mean(axis=1),weights=w[:,4])
            row.update(move=c/w[0,0]-1,gap=w[0,0]/ref-1,range=hi/lo-1,vwap_dist=c/vwap-1,log_value=np.log1p((w[:,4]*w[:,3]).sum()),last_volume_share=w[-1,4]/vol,close_location=(c-lo)/max(hi-lo,1),rvol=vol/med if med>0 else np.nan,orb_break=float(c>max(r[600][1],w[:2,1].max())),distance_cap=ceiling/c-1,tick_pct=tick(c)/c,prev_ret=pr.close/pr.previous-1,prev_log_value=np.log1p(pr.value),status='WATCH_EXPERIMENTAL_FEED_UNVERIFIED',cap=ceiling)
        except Exception as ex:res.append({'file':str(f),'status':'WAIT_INVALID_FILE','error':str(ex)})
    q=pd.DataFrame(res);mask=q.status.eq('WATCH_EXPERIMENTAL_FEED_UNVERIFIED') if len(q) else pd.Series([],dtype=bool)
    if mask.any():
        m,F0,gate,_=load(OUT/'intraday_tp_experimental.joblib');assert F0==F
        q.loc[mask,'p_tp_experimental']=m.predict_proba(q.loc[mask,F])[:,1]
        mpath=OUT/'intraday_ara_experimental.joblib'
        if mpath.exists():
            m,F0,_=load(mpath);assert F0==F
            q.loc[mask,'p_ara_after_open_experimental']=m.predict_proba(q.loc[mask,F])[:,1]
    q.to_csv(a.output,index=False)
    print('Opening model only; feed freshness and real-time licensing not verified. No trade signals.')
if __name__=='__main__':main()
