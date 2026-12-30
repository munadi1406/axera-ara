"""AXERA V15. Offline paper ledger. No order interface."""
import argparse,datetime as dt,hashlib,json,statistics,subprocess,zipfile,re,math
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from zoneinfo import ZoneInfo
TZ=ZoneInfo('Asia/Makassar')
TEST='2026-12-30'; START='2027-01-04'; END='2027-06-30'
import csv
sample=Path(__file__).with_name('liquid100.csv').read_bytes()
if hashlib.sha256(sample).hexdigest()!='802eeab5ee841f8376cbf386b6d4c41d153371883c2cb4ff000d75b13eeb0bbd':raise ValueError('sample hash')
PROBE=[row['ticker'] for row in csv.DictReader(sample.decode().splitlines())]
BASE='https://www.idx.co.id/primary/TradingSummary/'
def now():return dt.datetime.now(TZ)
def digest(b):return hashlib.sha256(b).hexdigest()
def raw(x):return json.dumps(x,sort_keys=True,separators=(',',':'),allow_nan=False).encode()
def check(ok,msg):
 if not ok:raise ValueError(msg)
def fetch(url):
 b=subprocess.check_output(['curl','-fsSL','--max-time','28','--retry','1','-A','Mozilla/5.0',url],timeout=65)
 return b
def idxurl(day):return BASE+'GetStockSummary?date='+day.replace('-','')+'&start=0&length=2000'
def parse(b,day):
 x=json.loads(b);a=x['data'];d={r['StockCode']:r for r in a}
 check(len(d)==len(a)==x['recordsTotal'] and len(d)>=500,'partial IDX')
 check(all(r['Date'][:10]==day for r in a),'stale IDX')
 return d
def yahoo(day,t):
 check(re.fullmatch('[A-Z0-9]{4}',t),'ticker')
 ts=int(dt.datetime.fromisoformat(day+'T10:00:00+08:00').timestamp())
 return f'https://query1.finance.yahoo.com/v8/finance/chart/{t}.JK?period1={ts}&period2={ts+300}&interval=1m',ts
def first(day,t,b):
 q=json.loads(b)['chart']['result'][0]
 check(q['meta']['symbol']==t+'.JK' and q['meta']['currency']=='IDR' and q['meta']['exchangeName']=='JKT','identity')
 check(q['timestamp'][0]==yahoo(day,t)[1] and q['meta']['dataGranularity']=='1m','wrong bar')
 v=q['indicators']['quote'][0]
 return {k:v[k][0] for k in ('open','high','low','close','volume')}
def usable(v):return isinstance(v,(float,int)) and math.isfinite(v) and v>0
def observation(d,bars,morning=None):
 out={}
 for t,b in bars.items():
  r=d.get(t,{})
  o=r.get('OpenPrice');f=r.get('FirstTrade');y=(b or {}).get('open');ref=r.get('Previous')
  u=tick(ref) if usable(ref) else None
  prices=[o,f,y]
  prior=(morning or {}).get(t,{})
  prices.extend(a for a in [prior.get('open'),prior.get('firstTrade'),(prior.get('bar') or {}).get('open')] if usable(a))
  why=None
  if not usable(o):why='MISSING_IDX_OPEN'
  elif not usable(f):why='MISSING_FIRST_TRADE'
  elif not usable(y):why='MISSING_1M'
  elif not u or not all(usable(r.get(k)) for k in ('Low','High','Volume')):why='INVALID_IDX'
  elif not all(usable(b.get(k)) for k in ('low','high')) or not b['low']<=y<=b['high']:why='INVALID_BAR'
  elif max(prices)-min(prices)>u:why='OVER_ONE_TICK'
  elif not r['Low']<=min(prices)<=max(prices)<=r['High']:why='OUTSIDE_RANGE'
  out[t]=dict(open=o,firstTrade=f,bar=b,verified=why is None,reason=why,tick=u,
   buyBase=max(prices) if not why else None,withSlippage=max(prices)+u if not why else None)
 return out
def summary(obs):
 n=len(obs);u=sum(not z['verified'] for z in obs.values())
 return dict(n=n,verified=n-u,unverified=u,unverified_pct=100*u/n if n else None)
def get_idx(day,files,errors):
 for url in [idxurl(day),idxurl(day).replace('www.idx.co.id','www.idx.id')]:
  try:
   data=fetch(url);rows=parse(data,day);files['idx.json']=data
   return rows,url
  except Exception as ex:errors[url]=str(ex)
 raise ValueError('IDX unavailable')
def tick(p):return 1 if p<200 else 2 if p<500 else 5 if p<2000 else 10 if p<5000 else 25
def signal(a):
 # [previous,high,close,volume,value] oldest first. Input adjusted to T.
 if len(a)!=50 or any(not x or x[2]<=0 for x in a):return []
 c=[x[2] for x in a];v=[x[3] for x in a];m=statistics.mean(c[-20:]);p=c[-1]
 if statistics.median(x[4] for x in a[-20:])<10**9 or v[-1]<=0:return []
 return [k for k,b in zip('ABC',[
 m>statistics.mean(c) and m<=p<=m*1.02 and p>c[-2],
 p>max(x[1] for x in a[-21:-1]) and v[-1]*20>=2*sum(v[-21:-1]),
 p*100>=110*c[-6] and p>m and c[-2]<=p<=c[-2]*1.05]) if b]
def gate(n,u):
 check(0<=u<=n,'bad denominator')
 return 'NO_DATA' if not n else 'BELUM TERVALIDASI' if 20*u>n else 'DALAM BATAS 5%'
def initial():return {k:{'cash':100000000,'positions':{},'trades':{},'signals':[]} for k in 'ABC'}
def step(s,d,obs,ev,day):
 logs=[]
 for k,b in s.items():
  pos=b['positions'];tr=b['trades']
  for t in b['signals']:
   r=d.get(t,{});e=ev.get(t,{});i=day+'/'+t
   if e.get('entry') in ['LOCK_ARA','SUSPENDED'] and e.get('source'):
    logs.append([k,t,'NO_FILL',e['entry']]);continue
   if not (obs.get(t,{}).get('verified') and e.get('entry')=='CLEAR' and e.get('source') and e.get('action')=='NONE' and r.get('Previous',0)>0):
    tr[i]='UNVERIFIED';logs.append([k,t,'UNVERIFIED']);continue
   p=obs[t]['withSlippage'];cost=p*1.0015
   if p>r['High']:
    tr[i]='UNVERIFIED';logs.append([k,t,'UNVERIFIED']);continue
   qty=100*int(min(20000000,b['cash'])/(100*cost))
   if not qty:logs.append([k,t,'NO_CASH']);continue
   check(t not in pos and len(pos)<5,'position limit')
   b['cash']-=qty*cost;pos[t]=dict(id=i,qty=qty,paid=qty*cost,age=0)
   tr[i]='OPEN';logs.append([k,t,'BUY_PAPER',qty,p])
  for t,x in list(pos.items()):
   x['age']+=1;r=d.get(t,{});e=ev.get(t,{});i=x['id']
   if e.get('action')!='NONE' or not e.get('source'):
    x['blocked']=True;tr[i]='UNVERIFIED';logs.append([k,t,'UNVERIFIED_ACTION']);continue
   if x.get('blocked') or x['age']<5:continue
   if e.get('exit') in ['LOCK_ARB','SUSPENDED']:
    logs.append([k,t,'DEFER',e['exit']]);continue
   p=(r.get('Close') or 0)-tick(r.get('Previous') or 0)
   if not (e.get('exit')=='CLEAR' and r.get('Volume',0)>0 and r.get('Previous',0)>0 and 0<r['Low']<=p<r['Close']<=r['High']):
    tr[i]='UNVERIFIED';logs.append([k,t,'UNVERIFIED_EXIT']);continue
   proceeds=x['qty']*p*.9975;b['cash']+=proceeds
   if tr[i]!='UNVERIFIED':tr[i]='CLOSED'
   logs.append([k,t,'SELL_PAPER',x['qty'],p,proceeds-x['paid'],proceeds/x['paid']-1]);del pos[t]
  b['signals']=[]
 return logs
def freeze(s,hist,events):
 pool=[];bad=[]
 for t in hist[-1][1]:
  if not re.fullmatch('[A-Z0-9]{4}',t):continue
  a=[z.get(t) for _,z in hist]
  if not all(a):continue
  if any(a[j][0]!=a[j-1][2] for j in range(1,len(a))) or events.get(t,{}).get('action') not in (None,'NONE'):
   bad.append(t);continue
  for k in signal(a):pool.append((k,-statistics.median(r[4] for r in a[-20:]),t))
 for k,_,t in sorted(pool):
  b=s[k]
  if t not in b['positions'] and len(b['positions'])+len(b['signals'])<5:b['signals'].append(t)
 return bad
def loadzip(path):
 with zipfile.ZipFile(path) as z:return json.loads(z.read('state.json'))
def before(receipt,day):
 ts=dt.datetime.fromisoformat(receipt.replace('Z','+00:00'))
 check(ts.tzinfo and ts.astimezone(TZ)<dt.datetime.fromisoformat(day+'T09:30:00+08:00'),'late receipt')
def run():
 p=argparse.ArgumentParser();p.add_argument('phase',choices=['open','close']);p.add_argument('--prev');p.add_argument('--receipt');p.add_argument('--review');p.add_argument('--morning');p.add_argument('--next');args=p.parse_args()
 clock=now();day=str(clock.date());am=args.phase=='open'
 check(day==TEST or START<=day<=END,'outside window')
 check((1005<=clock.hour*100+clock.minute<1700) if am else clock.hour>=17,'outside phase')
 files={};trial=day==TEST
 if trial:
  hist=json.loads(Path('warm.json').read_bytes());s=initial();parent=None
 else:
  a=loadzip(args.prev);before(args.receipt,day)
  check(a['phase']=='close' and a['next']==day and a['ready'] and a['day']<day,'no validated premarket record')
  hist=a['history'];s=a['books'];parent=digest(Path(args.prev).read_bytes())
  check(a['engine']==digest(Path(__file__).read_bytes()),'engine changed')
 codes=sorted(set(PROBE if trial else [t for b in s.values() for t in b['signals']]))
 errors={};bars={};sources={}
 def pull(t):
  url,_=yahoo(day,t);sources[t]=url
  try:
   b=fetch(url);files[t+'.json']=b;bars[t]=first(day,t,b)
  except Exception as ex:errors[t]=str(ex);bars[t]=None
 with ThreadPoolExecutor(5) as pool:list(pool.map(pull,codes))
 try:
  d,endpoint=get_idx(day,files,errors)
 except Exception as ex:
  if not am and not trial:raise
  errors['IDX']=str(ex);d={};endpoint=None
 obs=observation(d,bars)
 state=dict(day=day,phase=args.phase,at=now().isoformat(),parent=parent,engine=digest(Path(__file__).read_bytes()),idx=endpoint,sources=sources,observations=obs,errors=errors,ready=False)
 if not am:
  review=json.loads(Path(args.review).read_bytes());check(review['day']==day and review['calendar'] and review['references'],'review missing')
  ev=review['events'];state['review']=review
  if review.get('complete'):
   required=set(codes).union(*(set(b['positions']) for b in s.values()))
   check(all({'entry','exit','source','action'}<=set(ev.get(t,{})) for t in required),'incomplete event review')
  if args.morning:
   m=loadzip(args.morning);check(m['day']==day and m['phase']=='open' and m['parent']==parent,'wrong morning')
   state['morning']=digest(Path(args.morning).read_bytes())
   if trial:check(set(m['observations'])==set(PROBE),'wrong control sample')
   obs=observation(d,bars,m['observations']);state['observations']=obs
  check(hist[-1][0]<day and len(hist)==49,'history')
  hist.append([day,{t:[r[f] for f in ('Previous','High','Close','Volume','Value')] for t,r in d.items()}])
  if not trial:state['log']=step(s,d,obs,ev,day)
  state['unresolved_history']=freeze(s,hist,ev) if day<END else []
  if day<END:check(args.next and args.next>day and (not trial or args.next==START),'next session')
  if trial:check(len(obs)==100 and set(obs)==set(PROBE),'sample drift')
  state.update(history=hist[-49:],books=s,next=args.next,ready=(not trial or any(v['verified'] for v in obs.values())) and bool(review.get('complete')) and bool(args.morning))
  n=sum(len(b['trades']) for b in s.values());u=sum(list(b['trades'].values()).count('UNVERIFIED') for b in s.values())
  state.update(attempts=n,unverified=u,quality=gate(n,u))
  for b in s.values():
   b['quality']=gate(len(b['trades']),list(b['trades'].values()).count('UNVERIFIED'))
  try:
   j=fetch((endpoint or idxurl(day)).split('GetStockSummary')[0]+'GetIndexSummary?date='+day.replace('-','')+'&start=0&length=2000')
   state['IHSG']=next(r['Close'] for r in json.loads(j)['data'] if r['IndexCode']=='COMPOSITE' and r['Date'][:10]==day)
  except Exception:errors['IHSG']='missing'
 state['openAudit']=summary(obs)
 if trial:state['sample_sha256']=digest(sample)
 state['hashes']={k:digest(v) for k,v in files.items()}
 name='V15-'+day+'-'+args.phase+'.zip'
 with zipfile.ZipFile(name,'x',zipfile.ZIP_DEFLATED) as z:
  for k,b in files.items():z.writestr(k,b)
  z.writestr('state.json',raw(state))
 print(name,digest(Path(name).read_bytes()),'ready',state['ready'],'verified',sum(o['verified'] for o in obs.values()),'of',len(obs),errors)
if __name__=='__main__':run()
