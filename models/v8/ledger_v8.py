"""Append-only V8 paper forecasts. No V4–V7 ledger modifications."""
from pathlib import Path
from datetime import datetime
import argparse,hashlib,json
import pandas as pd
from score_v8 import run,Z
from model_v8 import NEW
from ledger_v7 import create_once,digest
def record(csv):
    now=datetime.now(Z);raw=csv.read_bytes();q=run(pd.read_csv(csv),now)
    k=int(q.checkpoint.iloc[0])
    cols=['ticker','checkpoint','data_timestamp','observed_at','source','feed_status','v5_ara','v8_ara','v7_ev','v8_ev','v8_positive','v8_bad_fill','research_status','execution_enabled']
    f=q[cols].to_json(orient='records',double_precision=12)
    event={'created_at_wita':now.isoformat(),'experimental':True,'execution_enabled':False,'input_sha256':digest(raw),'model_sha256':digest((NEW/'v8_models.joblib').read_bytes()),'forecast_sha256':digest(f.encode()),'forecasts':json.loads(f),'note':'No retrospective recording. Score input metadata externally verified; not a market-data service.'}
    out=NEW/'prospective'/f'{now.date()}_{k}.json';create_once(out,event);return out
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('csv',type=Path);print(record(p.parse_args().csv))
