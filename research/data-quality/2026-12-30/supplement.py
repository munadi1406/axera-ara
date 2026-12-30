import csv, io, json, zipfile, collections as C, pathlib, math
import numpy as np
import pandas as pd
B=pathlib.Path('/tmp/risan-full'); O=B/'out'; START,END='2023-10-30','2026-12-28'
def rows(z,p):
 with z.open(p) as f:yield from csv.DictReader(io.TextIOWrapper(f,encoding='utf-8-sig'))
with zipfile.ZipFile('axera-archives/AXERA-V15-Audit.zip') as z:
 s=pd.DataFrame(rows(z,'sample.csv')); check=pd.DataFrame(rows(z,'check200.csv')); legacy_gate=list(rows(z,'gate.csv'))
codes=set(s.code); data=[]
with zipfile.ZipFile('axera-archives/Axera-ARA-Predictor-v6.zip') as z:
 for p in z.namelist():
  if '/daily/' not in p or not p.endswith('.json'):continue
  d=p[-15:-5]
  if START<=d<=END:
   for a in json.loads(z.read(p)):
    if a[0] in codes:data.append([d,*a[:7]])
x=pd.DataFrame(data,columns=['date','code','prev','o','h','l','c','vol']).sort_values(['code','date'])
x['prior']=x.groupby('code').c.shift()
ys=[]; div=C.Counter(); div_by={}
with zipfile.ZipFile(B/'source.zip') as z:
 pfx=next(p.split('/')[0]+'/' for p in z.namelist() if '/data/idx/stocks.csv' in p)
 ps=set(z.namelist())
 for p in ps:
  if '/data/corporate-actions/dividends/' in p and p.endswith('.csv'):
   a=[r for r in rows(z,p) if START<=r.get('ex_date','')<=END]; div['dividends_events_in_window']+=len(a);div['dividends_tickers_with_event']+=bool(a);div_by[pathlib.Path(p).stem]=len(a)
 for t in codes:
  p=pfx+'data/yahoo/prices/'+t+'.csv'
  if p not in ps:continue
  y=pd.DataFrame(r for r in rows(z,p) if START<=r['date']<=END)
  if y.empty:continue
  y=y.rename(columns={'open':'yo','high':'yh','low':'yl','close':'yc','volume':'yv'});y['code']=t
  for f in ['yo','yh','yl','yc','yv']:y[f]=pd.to_numeric(y[f],errors='coerce')
  p=pfx+'data/corporate-actions/splits/'+t+'.csv';factor=np.ones(len(y))
  if p in ps:
   for r in rows(z,p):
    if START<=r['date']<=END:factor[y.date<r['date']]*=float(r['numerator'])/float(r['denominator'])
  for f in ['yo','yh','yl','yc']:y[f]=(y[f]*factor).round(3)
  ys.append(y[['code','date','yo','yh','yl','yc','yv']])
y=pd.concat(ys)
a=x[x.vol>0].merge(y,on=['code','date'],how='left',validate='1:1')
a['covered']=(a[['yo','yh','yl','yc']]>0).all(axis=1)
a['bad']=a.covered&((a.yh<a[['yo','yc','yl']].max(axis=1))|(a.yl>a[['yo','yc']].min(axis=1)))
a['badIDX']=(a.h<a[['o','c','l']].max(axis=1))|(a.l>a.c)|((a.o>0)&(a.l>a.o))|(a.l<=0)
a['tick']=np.select([a.prev<200,a.prev<500,a.prev<2000,a.prev<5000],[1,2,5,10],default=25)
for f in 'ohlc':a['err_'+f]=((a[f]-a['y'+f]).abs()/a.tick).where((a[f]>0)&(a['y'+f]>0))
a['copyY']=((a.yo-a.prior).abs()<.001).astype(float).where((a.yo>0)&(a.prior>0))
a['copyI']=(a.o==a.prior).astype(float).where((a.o>0)&(a.prior>0))
a['misCopy']=a.copyY.where(a.copyI==0)
a.loc[a.badIDX,['err_o','copyI','misCopy']]=np.nan
pairs=a[a.err_o.notna()]; c=pairs.dropna(subset=['copyY','copyI'])
pc=a.groupby('code').covered.mean(); allerr=a[['err_'+f for f in 'ohlc']].stack()
third=check.merge(a[['code','date','yo']],on=['code','date'],how='left')
r={'rows':len(a),'coverage':float(a.covered.mean()),'covered_n':int(a.covered.sum()),'per_ticker_min':float(pc.min()),'per_ticker_below_98_count':int((pc<.98).sum()),'open_pairs':len(pairs),'open_codes':int(pairs.code.nunique()),'open_years':sorted(pairs.date.str[:4].unique()),'bad_yahoo':int(a.bad.sum()),'bad_idx':int(a.badIDX.sum()),'copy_yahoo':float(c.copyY.mean()),'copy_idx':float(c.copyI.mean()),'false_copy':float(a.misCopy.mean()),'over_2_ticks':float((allerr>2).mean()),'third_sample_with_yahoo_open':int((third.yo>0).sum()),'third_verified':0}
for f in 'ohlc':
 v=a['err_'+f].dropna();r[f+'_n']=len(v);r[f+'_within_tick']=float((v<=1).mean())
g={'sample':len(s)==100 and sum(s.liquid=='True')>=70 and sum(s.removed=='True')>=10,'coverage':r['coverage']>=.995,'per_ticker':r['per_ticker_min']>=.98,'open_pairs':r['open_pairs']>=1000 and r['open_codes']>=30 and r['open_years']==['2023','2024','2025','2026'],'open':r['o_within_tick']>=.98,'high':r['h_within_tick']>=.99,'low':r['l_within_tick']>=.99,'close':r['c_within_tick']>=.995,'over_2_ticks':r['over_2_ticks']<=.001,'price_consistency':r['bad_yahoo']+r['bad_idx']==0,'copy_gap':abs(r['copy_yahoo']-r['copy_idx'])<=.03,'false_copy':r['false_copy']<=.01,'third_source':None,'corporate_actions_verified':None,'historical_boards_verified':None}
r['diagnostic_gate']={k:'UNVERIFIED' if v is None else 'PASS' if v else 'FAIL' for k,v in g.items()}
report=json.load(open(O/'summary.json'));report['corporate_actions'].update(div);report['risan_yahoo_locked_sample_diagnostic']=r;report['prior_locked_gate']=legacy_gate
(O/'summary.json').write_text(json.dumps(report,indent=2))
t=pd.read_csv(O/'ticker_audit.csv');t['dividends_events']=t.ticker.map(div_by).fillna(0).astype(int);t.to_csv(O/'ticker_audit.csv',index=False)
print(json.dumps(r,indent=2));print(div)
