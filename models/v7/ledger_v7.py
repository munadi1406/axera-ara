"""Separate append-only prospective research ledger. Never modifies V4–V6 ledger.
Do not backfill forecasts. Call during the validated checkpoint only.
"""
import argparse,hashlib,json
from pathlib import Path
from datetime import datetime
import pandas as pd
from score_v7 import run,Z
from model_v7 import NEW
def digest(b):return hashlib.sha256(b).hexdigest()
def create_once(path,payload):
    path.parent.mkdir(parents=True,exist_ok=True)
    with path.open('x',encoding='utf8') as f:json.dump(payload,f,indent=2,allow_nan=False)
def record(path):
    raw=path.read_bytes();q=pd.read_csv(path)
    now=datetime.now(Z);r=run(q,now);k=int(r.checkpoint.iloc[0])
    forecast=r[['ticker','checkpoint','data_timestamp','observed_at','source','feed_status','fill_label_p','positive_p','bad_fill_p','ev','research_status','execution_enabled']].to_json(orient='records',double_precision=12)
    event={'created_at_wita':now.isoformat(),'experimental':True,'execution_enabled':False,'input_sha256':digest(raw),'model_sha256':digest((NEW/'intraday_v7.joblib').read_bytes()),'forecast_sha256':digest(forecast.encode()),'forecasts':json.loads(forecast),'note':'Source/session status supplied externally; not independently verified by ledger. No retroactive signing or automatic trade.'}
    out=NEW/'prospective'/f'{now.date()}_{k}.json';create_once(out,event);return out
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('snapshot',type=Path);a=p.parse_args();print(record(a.snapshot))
