import pandas as pd,numpy as np,json
from pathlib import Path
def dt(t):return pd.to_datetime(t,unit='s',utc=True).tz_convert('Asia/Jakarta').strftime('%Y-%m-%d')
x=pd.read_pickle('idx.pkl');s=pd.read_csv('sample.csv')
assert len(s)==100 and s.liquid.sum()>=70 and s.removed.sum()>=10
y=[];events=[]; keys=['date','code'];fields=list('ohlc')
for p in sorted(Path('y').glob('*.json')):
 q=json.load(p.open())['chart']['result'][0];b=q['indicators']['quote'][0]
 if not b.get("open"):continue
 z=pd.DataFrame({f[0]:b[f] for f in ['open','high','low','close','volume']})
 z['date']=dt(q['timestamp']);z['code']=p.stem;z['factor']=1.
 for kind,es in q.get('events',{}).items():
  for e in es.values():
   d=dt(e['date']);events.append((p.stem,d,kind,str(e)))
   if kind=='splits':z.loc[z.date<d,'factor']*=e['numerator']/e['denominator']
 for f in fields:z['y'+f]=(z[f]*z.factor).round(3)
 y.append(z)
y=pd.concat(y);pd.DataFrame(events,columns=['code','date','type','source']).to_csv('events.csv',index=False)
print('duplicates IDX Yahoo',x.duplicated(keys).sum(),y.duplicated(keys).sum())
assert y.date.between('2023-10-30','2026-12-28').all()
print('unpaired dates traded yahoo',len(y[y.v>0].merge(x[keys],how='left',indicator=True).query('_merge=="left_only"')))
x['prior']=x.groupby('code').c.shift()
a=x[x.vol>0].merge(y[keys+['factor','v','yo','yh','yl','yc']],on=keys,how='left',validate='1:1')
a['covered']=(a[['yo','yh','yl','yc']]>0).all(axis=1)
a['bad']=a.covered & ((a.yh<a[['yo','yc','yl']].max(axis=1))|(a.yl>a[['yo','yc']].min(axis=1)))
a['bad_idx']=(a.h<a[['o','c','l']].max(axis=1))|(a.l>a.c)|((a.o>0)&(a.l>a.o))|(a.l<=0)
a['tick']=np.select([a.prev<200,a.prev<500,a.prev<2000,a.prev<5000],[1,2,5,10],default=25)
for f in fields:
 a['err_'+f]=((a[f]-a['y'+f]).abs()/a.tick).where((a[f]>0)&(a['y'+f]>0))
a['copyY']=((a.yo-a.prior).abs()<.001).astype(float).where((a.yo>0)&(a.prior>0))
a['copyI']=(a.o==a.prior).astype(float).where((a.o>0)&(a.prior>0))
a['misCopy']=a.copyY.where(a.copyI==0)
a['unknownCopy']=a.copyY.where(a.o==0)
a['openMissing']=a.o==0
a['year']=a.date.str[:4]
a=a.merge(s[['code','liquid','removed']],on='code')
def stats(b):
 o=b[b.err_o.notna()]; c=o.dropna(subset=['copyY','copyI'])
 r=dict(rows=len(b),n=b.code.nunique(),missingOpen=b.openMissing.sum(),coverageN=b.covered.sum(),coverage=b.covered.mean(),bad=b.bad.sum(),badIDX=b.bad_idx.sum(),openN=len(o),openCodes=o.code.nunique(),copyN=len(c),copyYahoo=c.copyY.mean(),copyIDX=c.copyI.mean(),falseN=b.misCopy.sum(),falseDen=b.misCopy.count(),falseRate=b.misCopy.mean(),unknownCopy=b.unknownCopy.mean(),unknownN=b.unknownCopy.count(),allCopy=b.copyY.mean())
 for f in fields+['all']:
  v=b['err_'+f].dropna() if f!='all' else b[['err_'+j for j in fields]].stack().dropna()
  r.update({f+'_N':len(v),f+'_exact':(v==0).mean(),f+'_match':(v<=1).mean(),f+'_gt2':(v>2).sum(),f+'_rate2':(v>2).mean()})
 return r
r={'total':stats(a)}
for col in ['year','liquid','removed','code']:
 for k,b in a.groupby(col):r[col+'_'+str(k)]=stats(b)
r=pd.DataFrame(r).T
r.to_csv('metrics.csv')
print(r.iloc[:9,:17].to_string());print(r.iloc[0,17:].to_string());print('under98',r.loc[(r.index.str.startswith('code_'))&(r.coverage<.98),'coverage'])
print(a.groupby('code').factor.max().loc[lambda x:x>1])
print(a.groupby('code').err_c.apply(lambda e:(e>1).sum()).nlargest(10))
a[a.bad|a.bad_idx|a.filter(regex='^err_').gt(1).any(axis=1)|a.misCopy.eq(1)].to_csv('exceptions.csv',index=False)
z=pd.read_csv('check200.csv').merge(a[keys+['yo','tick']],on=keys,validate='1:1'); print('third',z.yo.count())
z['third_open']=np.nan;z.to_csv('third.csv',index=False)
v=a.copy()
v.loc[v.bad_idx,['err_o','copyI','misCopy']]=np.nan
print('Valid open metrics',stats(v))
print('na',set(s.code)-set(a.code),'zeroYahooVolume',len(a[a.covered & ~(a.v>0)]))
print('missing',a[(a.o==0)&a.covered].shape)
print('liquidDays',a[a.med>=1e9].code.nunique())
print('errors',a.filter(regex='^err_').gt(2).any(axis=1).sum())
print('total check',a[a.covered].shape)
print('valid unmatched previous',a[a.prev.ne(a.prior)&a.prior.notna()].shape)
print('flat test',len(a[(a.v==0)&(a.yo==a.yc)&(a.yc==a.yl)&(a.yc==a.yh)]))
print('nontrading Yahoo active',len(y[y.v>0].merge(x[keys+['vol']]).query('vol==0')))
def export(b,filename):
 rows={'total':stats(b)}
 for col in ['year','liquid','removed','code']:
  for k,w in b.groupby(col):rows[col+'_'+str(k)]=stats(w)
 pd.DataFrame(rows).T.to_csv(filename)
export(v,'valid.csv')
export(v[(v.v>0)&v.covered],'positive_volume.csv')
v[v.covered & ~(v.v>0)].to_csv('no_volume.csv',index=False)
v[(v.prev!=v.prior)&v.prior.notna()].to_csv('reference.csv',index=False)
s.merge(v.groupby('code').agg(sessions=('date','size'),complete=('covered','sum'),coverage=('covered','mean')),on='code',how='left').to_csv('coverage.csv',index=False)
import hashlib
paths=[*sorted(Path('y').glob('*.json')),*sorted(Path('../v8/axera_v8/data/daily').glob('20*.json'))]
Path('hashes.txt').write_text(''.join(hashlib.sha256(p.read_bytes()).hexdigest()+'  '+str(p)+'\n' for p in paths if p.parent.name=='y' or '2023-10-30'<=p.stem<='2026-12-28'))
print('valid all copy',v.copyY.sum(),v.copyY.count(),v.unknownCopy.sum(),v.unknownCopy.count())
