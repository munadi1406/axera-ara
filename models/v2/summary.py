import json,csv
m=json.load(open('evaluation.json'))
for k in ('v1','frozen','ara_p','ret1','up5','up10'):
 a=m[k]
 print(k,a['n'],a['hits'],round(a['auc'],4),round(a['ap'],5),(round(a['brier'],7) if a['brier']!=None else 'NA'),[(a['top'][n]['hits'],a['top'][n]['days_with_hit']) for n in ['1','3','5','10']])
print(m['bins'])
for f in m['folds']:print(f['start'],f['end'],f['v1']['10']['hits'],f['ara_p']['10']['hits'])
print(list(csv.DictReader(open('today.csv')))[:3])
