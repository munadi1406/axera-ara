import zipfile,json,hashlib,pandas as pd,datetime
from pathlib import Path
from zoneinfo import ZoneInfo
from collections import defaultdict
P=Path('inputs')
with zipfile.ZipFile('../Axera-ARA-Predictor-v12.zip') as z:
 m=json.loads(z.read('axera_v12/MANIFEST.json'))
 for f,o in [('results/predictions.csv','v12.csv'),('requirements.txt','../requirements.txt')]:
  b=z.read('axera_v12/'+f);assert hashlib.sha256(b).hexdigest()==m[f];(P/o).write_bytes(b)
with zipfile.ZipFile('../status_review/Axera-ARA-Predictor-v8.zip') as z:
 def read(k):return json.loads(z.read('axera_v8/'+k))
 dates=[x for x in read('data/sessions.json') if x<='2026-12-21'][-61:]
 boards={x['Code']:x['ListingBoard'] for x in read('data/board_2026-12-21.json')['data']}
 out=[]
 for day in dates:
  for row in read('data/daily/'+day+'.json'):
   out.append([day,boards.get(row[0])]+row[:9])
 pd.DataFrame(out,columns='day board ticker previous open high low close volume value frequency'.split()).to_csv(P/'daily.csv.gz',index=False)
 bars=[];seen=set()
 for f in z.namelist():
  if not f.endswith('_5m.json') or '/bars/' not in f:continue
  q=json.loads(z.read(f))
  if 'chart' in q:q=q['chart']['result'][0]
  t=q['meta']['symbol'].split('.')[0]
  if t in seen:continue
  seen.add(t);b=q['indicators']['quote'][0]
  for j,ts in enumerate(q['timestamp']):
   dt=datetime.datetime.fromtimestamp(ts,ZoneInfo('Asia/Makassar'));k=dt.hour*60+dt.minute
   if 600<=k<=700 and str(dt.date()) in dates[1:] and dt.second==0 and k%5==0:
    bars.append([str(dt.date()),t,k]+[b[c][j] for c in ('open','high','low','close','volume')])
 print(len(seen),len(bars),dates[1],dates[-1],flush=True)
 pd.DataFrame(bars,columns='day ticker minute open high low close volume'.split()).to_csv(P/'bars.csv.gz',index=False,compression={'method':'gzip','compresslevel':2})
