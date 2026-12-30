"""Fetch only missing eligible tickers from public Yahoo chart feed, bounded concurrency.
Stop on provider denial/rate limiting. Store only completed historical dates <= cutoff.
"""
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor,as_completed
import json,urllib.request,urllib.error,time,hashlib,threading,datetime
from zoneinfo import ZoneInfo
import pandas as pd
ROOT=Path(__file__).parent;DATA=ROOT/'data_v8';OUT=ROOT/'output_v8';Z=ZoneInfo('Asia/Makassar')
STOP=threading.Event()
def fetch(t):
    if STOP.is_set():return dict(ticker=t,status='SKIPPED_RATE_LIMIT')
    url=f'https://query1.finance.yahoo.com/v8/finance/chart/{t}.JK?range=60d&interval=5m'
    try:
        req=urllib.request.Request(url,headers={'User-Agent':'Mozilla/5.0','Accept':'application/json'})
        with urllib.request.urlopen(req,timeout=18) as r: raw=r.read()
        obj=json.loads(raw)['chart']['result'][0]
        if obj['meta']['symbol']!=t+'.JK':raise ValueError('symbol mismatch')
        times=obj.get('timestamp',[])
        ii=[i for i,x in enumerate(times) if datetime.datetime.fromtimestamp(x,Z).date().isoformat()<='2026-12-21']
        if not ii:return dict(ticker=t,status='NO_HISTORICAL_BARS')
        quotes=obj['indicators']['quote'][0]
        trimmed={'meta':{'symbol':obj['meta']['symbol'],'exchangeName':obj['meta'].get('exchangeName'),'dataGranularity':'5m'},'timestamp':[times[i] for i in ii],'indicators':{'quote':[{k:[v[i] for i in ii] for k,v in quotes.items()}]}}
        if not any(x is not None and x>0 for x in trimmed['indicators']['quote'][0]['volume']):return dict(ticker=t,status='NO_POSITIVE_VOLUME')
        p=DATA/'bars'/f'psp_{t}_5m.json';p.write_text(json.dumps(trimmed,separators=(',',':')))
        return dict(ticker=t,status='OK',n=len(ii),first=datetime.datetime.fromtimestamp(times[ii[0]],Z).isoformat(),last=datetime.datetime.fromtimestamp(times[ii[-1]],Z).isoformat(),retrieved_at=datetime.datetime.now(Z).isoformat(),source='Yahoo chart 5m; historical cutoff only',raw_sha256=hashlib.sha256(raw).hexdigest(),trimmed_sha256=hashlib.sha256(p.read_bytes()).hexdigest())
    except urllib.error.HTTPError as e:
        if e.code in (401,403,429):STOP.set()
        return dict(ticker=t,status=f'HTTP_{e.code}')
    except Exception as e:return dict(ticker=t,status='ERROR',detail=str(e)[:160])
def main():
    eligible=pd.read_csv(ROOT/'output/v4_validation_predictions.csv',usecols=['ticker'])
    v=pd.read_csv(ROOT/'output/screen_v4_latest.csv')
    target=set(eligible.ticker)|set(v[v.status.str.startswith('SCORED')].ticker)
    old=set(p.name.split('_')[1] for p in (ROOT/'data/bars').glob('*.json'))
    priority=v.set_index('ticker').med_value20.to_dict()
    tickers=sorted(target-old,key=lambda t:(-float(priority.get(t,0) or 0),t))
    log=OUT/'fetch_log.jsonl'
    print('target',len(target),'archived',len(old),'missing',len(tickers),flush=True)
    # moderate concurrency; no auth bypass, no retries on access denial
    with ThreadPoolExecutor(max_workers=6) as ex, log.open('w') as f:
        futures={ex.submit(fetch,t):t for t in tickers}
        counts={}
        for i,j in enumerate(as_completed(futures),1):
            a=j.result();counts[a['status']]=counts.get(a['status'],0)+1
            f.write(json.dumps(a)+'\n');f.flush()
            if i%25==0 or i==len(tickers):print(i,counts,flush=True)
    print('done',counts,flush=True)
if __name__=='__main__':main()
