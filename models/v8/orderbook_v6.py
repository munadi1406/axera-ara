"""Authorized snapshot validator and feature archive. Not a feed, order router, or fitted model."""
from datetime import datetime,time
from zoneinfo import ZoneInfo
from pathlib import Path
import json,argparse,os,math,hashlib
Z=ZoneInfo('Asia/Makassar')
def aware(s):
    t=datetime.fromisoformat(s)
    if t.tzinfo is None:raise ValueError('Timezone required')
    return t.astimezone(Z)
def regular(t):
    a=t.hour*60+t.minute+t.second/60
    if t.weekday()>=5:return False
    return (600<=a<(750 if t.weekday()==4 else 780)) or ((900 if t.weekday()==4 else 870)<=a<1010)
def feature(s,now,calendar_verified=False):
    if not calendar_verified:return {'status':'WAIT_CALENDAR_UNVERIFIED'}
    if s.get('feed_status')!='live_operator_verified':return {'status':'WAIT_FEED_NOT_VERIFIED'}
    if not regular(now.astimezone(Z)):return {'status':'WAIT_OUTSIDE_SESSION'}
    ex,received=aware(s['exchange_time']),aware(s['received_at'])
    if not (0<=(now-ex).total_seconds()<=30 and 0<=(now-received).total_seconds()<=30 and ex<=received):return {'status':'WAIT_STALE_OR_INVALID_TIMESTAMP'}
    if not s.get('source') or not s.get('ticker') or s.get('quantity_unit') not in ('shares','lots'):raise ValueError('Missing source/ticker/quantity unit')
    b=[tuple(map(float,x)) for x in s['bids']];a=[tuple(map(float,x)) for x in s['asks']]
    if min(len(b),len(a))<3:return {'status':'WAIT_INSUFFICIENT_DEPTH'}
    if any(not (math.isfinite(p) and math.isfinite(q) and p>0 and q>0) for p,q in b+a):raise ValueError('Invalid depth')
    if not all(b[i][0]>b[i+1][0] for i in range(len(b)-1)) or not all(a[i][0]<a[i+1][0] for i in range(len(a)-1)) or b[0][0]>=a[0][0]:raise ValueError('Crossed, repeated or unsorted quotes')
    mid=(b[0][0]+a[0][0])/2
    r={'status':'WATCH_DEPTH_RESEARCH_ONLY','ticker':s['ticker'],'source':s['source'],'exchange_time':ex.isoformat(),'received_at':received.isoformat(),'spread_bps':10000*(a[0][0]-b[0][0])/mid,'microprice':(a[0][0]*b[0][1]+b[0][0]*a[0][1])/(b[0][1]+a[0][1]),'levels':min(len(b),len(a)),'quantity_unit':s['quantity_unit'],'orderbook_model_status':'NOT_TRAINED'}
    for k in (1,3,5):
        if len(b)>=k and len(a)>=k:
            x=sum(q for p,q in b[:k]);y=sum(q for p,q in a[:k]);r[f'imbalance_{k}']=(x-y)/(x+y);r[f'bid_depth_{k}']=x;r[f'ask_depth_{k}']=y
    return r
def archive(s,r,folder):
    assert r['status']=='WATCH_DEPTH_RESEARCH_ONLY'
    folder.mkdir(parents=True,exist_ok=True)
    record={'snapshot':s,'features':r}
    b=json.dumps(record,sort_keys=True,separators=(',',':')).encode()
    name=hashlib.sha256(b).hexdigest()
    f=folder/f'{name}.json'
    with f.open('xb') as x:x.write(b);x.flush();os.fsync(x.fileno())
    return f
def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('snapshot');p.add_argument('--calendar-verified',action='store_true');p.add_argument('--archive-dir');a=p.parse_args()
    s=json.loads(Path(a.snapshot).read_text());r=feature(s,datetime.now(Z),a.calendar_verified)
    if a.archive_dir and r['status']=='WATCH_DEPTH_RESEARCH_ONLY':r['saved']=str(archive(s,r,Path(a.archive_dir)))
    print(json.dumps(r,indent=2))
if __name__=='__main__':main()
