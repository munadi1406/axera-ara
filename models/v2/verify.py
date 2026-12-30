import json,glob,os,csv
from collections import Counter
sessions=json.load(open('sessions.json'))
assert len(sessions)==len(set(sessions))==750
counts=[]
for d in sessions:
    p='daily/'+d+'.json'
    x=json.load(open(p));counts.append(len(x))
    assert len(x)>700 and all(len(a)==12 for a in x)
    assert len(set(a[0] for a in x))==len(x),d
print('daily records',sum(counts),min(counts),max(counts))
e=json.load(open('evaluation.json'))
v=json.load(open('metrics.json'))
assert e['v1']['n']==v['test_n'] and e['v1']['hits']==v['test_positives']
assert e['v1']['top']==v['top']
p=list(csv.DictReader(open('today.csv')))
assert len(set(a['ticker'] for a in p))==len(p)>250
assert all(all(0<=float(a[k])<=1 for k in ('ara_p','up5_p','up10_p')) for a in p)
print('ranking',len(p),'nesting exceptions',sum(not float(a['ara_p'])<=float(a['up10_p'])<=float(a['up5_p']) for a in p))
assert set(a['next_date'] for a in csv.DictReader(open('oos.csv')))==set(sessions[-60:])
print('passed')
