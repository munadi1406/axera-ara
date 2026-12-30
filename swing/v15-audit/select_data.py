from base import *
rng=random.Random(1501)
g=g[g.index.str.fullmatch('[A-Z]{4}')].copy()
g['stratum']=df.groupby('code').remark.first().str[4]
g['liquid']=g.liq.ge(1e9)
g['removed']=g['last']<'2026-12-28'
def pick(x,k):
 a=[]
 for _,z in x.groupby('stratum'):
  a+=rng.sample(sorted(z.index),1)
 return a+rng.sample(sorted(set(x.index)-set(a)),k-len(a))
d=g[g.removed]
ids=rng.sample(sorted(d[d.active>0].index),min(10,sum(d.active>0)))
ids+=rng.sample(sorted(d[d.active==0].index),10-len(ids))
ids+=pick(g[~g.removed & g.liquid],75)+pick(g[~g.removed & ~g.liquid],15)
assert len(set(ids))==100
g.loc[ids].to_csv('sample.csv')
a=df[df.code.isin(ids)].copy()
a.to_pickle('idx.pkl')
a[(a.vol>0)&(a.o==0)].sample(200,random_state=1501)[['date','code']].to_csv('check200.csv',index=False)
print(g.loc[ids].groupby(['removed','liquid','stratum']).size(),ids[:10],flush=True)
