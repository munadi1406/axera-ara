"""Replay the same sixty picks with and without friction. Do not refit or change selection."""
import json,csv,statistics,collections,datetime as dt
def tick(p):return 1 if p<200 else 2 if p<500 else 5 if p<2000 else 10 if p<5000 else 25
from math import ceil,floor
rows=collections.defaultdict(list)
for r in csv.DictReader(open('scalp_test.csv')):rows[r['day']].append(r)
picks=[r for q in rows.values() for r in sorted(q,key=lambda a:-float(a['p_tp']))[:3]]
summ={}
for t in {r['ticker'] for r in picks}:
    q=json.load(open('bars/psp_'+t+'_5m.json'))
    b=q['indicators']['quote'][0]
    for i,x in enumerate(q['timestamp']):
        if (x+25200)%86400!=33600:continue
        day=str(dt.date(1970,1,1)+dt.timedelta(days=(x+25200)//86400))
        summ[t,day]=list(zip(*[b[k][i:i+12] for k in ('open','high','low','close','volume')]))
results={}
for slip,buy,sell in [(0,0,0),(0,.0015,.0025),(1,.0015,.0025)]:
    values=[]
    for r in picks:
        bars=summ[r['ticker'],r['day']];op=bars[0][0]
        entry=op+slip*tick(op);tp=ceil(entry*1.02/tick(entry*1.02))*tick(entry*1.02)
        sl=floor(entry*.99/tick(entry*.99))*tick(entry*.99)
        exit=bars[-1][3]
        for o,h,l,c,v in bars:
            if v<=0:continue
            if l<=sl:exit=min(sl,o);break
            if h>=tp:exit=tp;break
        exit=max(1,exit-slip*tick(exit-.01))
        val=exit*(1-sell)/(entry*(1+buy))-1
        if slip:assert abs(val-float(r['net']))<1e-8
        values.append(val)
    results[str((slip,buy,sell))]={'n':len(values),'mean':statistics.mean(values),'positive':sum(x>0 for x in values)}
print(results)
json.dump(results,open('sensitivity.json','w'),indent=2)
