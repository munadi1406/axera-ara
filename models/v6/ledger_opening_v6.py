"""Append-only forecast records for actual opening snapshots; offline evaluation."""
from datetime import datetime,time
from zoneinfo import ZoneInfo
from pathlib import Path
import json,hashlib,os,argparse
import pandas as pd
from model import DATA,OUT,COLS
from intraday_v5 import CHECKPOINTS
Z=ZoneInfo('Asia/Makassar');LEDGER=OUT/'ledger_opening_v6'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def write_new(p,b):
    with p.open('xb') as f:f.write(b);f.flush();os.fsync(f.fileno())
def freeze(q,day,k,asof,source):
    now=datetime.now(Z);t=now.hour*60+now.minute+now.second/60
    assert now.date().isoformat()==day and k<=t<k+5 and abs((now-asof).total_seconds())<=300
    assert k in CHECKPOINTS and q.day.eq(day).all() and q.requested_at_wita.eq(asof.isoformat()).all()
    assert q.source_status.eq('live_operator_verified').all()
    z=q[q.status.str.startswith('WATCH_')].copy();assert len(z)>0 and z.ticker.is_unique
    p=LEDGER/f'forecast_{day}_{k}.csv';j=p.with_suffix('.json')
    LEDGER.mkdir(exist_ok=True)
    modelhash=sha(OUT/'v6_models.joblib')
    for old in LEDGER.glob('forecast_*.json'):
        assert json.loads(old.read_text())['model_sha256']==modelhash,'Mixed model cohort'
    b=q.to_csv(index=False).encode();m={'day':day,'checkpoint':k,'created_at_wita':now.isoformat(),'source':source,'source_status':'operator verified, not independently certified','scored':len(z),'snapshot_rows':len(q),'model_sha256':modelhash,'sha256':hashlib.sha256(b).hexdigest(),'scope':'research only, no orders'}
    assert not p.exists() and not j.exists(),'Opening forecast already frozen'
    write_new(p,b);write_new(j,json.dumps(m,indent=2).encode());return m
def evaluate(day,k):
    now=datetime.now(Z)
    assert now.date().isoformat()>day or now.date().isoformat()==day and now.time()>=time(17,0)
    f=LEDGER/f'forecast_{day}_{k}.csv';m=json.loads(f.with_suffix('.json').read_text());assert sha(f)==m['sha256']
    d=pd.DataFrame(json.loads((DATA/'daily'/f'{day}.json').read_text()),columns=COLS);assert d.ticker.is_unique
    q=pd.read_csv(f);z=q[q.status.str.startswith('WATCH_')].merge(d[['ticker','previous','high','low','volume']],on='ticker',how='left',validate='one_to_one')
    z['valid']=z.reference.eq(z.previous)&z.volume.gt(0)&z.high.le(z.cap)&z.opening_high.le(z.high)&z.opening_low.ge(z.low)
    z['hit']=z.valid&z.high.eq(z.cap)
    r={'forecast_sha256':m['sha256'],'day':day,'checkpoint':k,'verified':int(z.valid.sum()),'candidate_count':len(z),'possible_ara_hits':int(z.hit.sum()),'ranking':{}}
    for key,col in [('daily_prior','prior_ara_pct'),('V5','v5_ara_pct'),('V6','ara_after_checkpoint_pct')]:
        r['ranking'][key]={}
        for n in (1,3,5,10):
            p=z.sort_values([col,'ticker'],ascending=[False,True]).head(n)
            r['ranking'][key][n]={'picks':len(p),'hits':int(p.hit.sum()),'verified':int(p.valid.sum()),'tickers':p.loc[p.hit,'ticker'].tolist()}
    write_new(LEDGER/f'result_{day}_{k}.json',json.dumps(r,indent=2).encode());return r
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--day',required=True);p.add_argument('--checkpoint',type=int,choices=CHECKPOINTS,required=True);a=p.parse_args();print(json.dumps(evaluate(a.day,a.checkpoint),indent=2))
