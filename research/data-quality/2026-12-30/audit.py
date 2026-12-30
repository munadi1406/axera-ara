import csv, io, json, zipfile, collections as C, hashlib, pathlib, math, statistics
from datetime import date
BASE=pathlib.Path('/tmp/risan-full')
OUT=BASE/'out'
START,END='2023-10-30','2026-12-28'
REF=pathlib.Path('axera-archives/Axera-ARA-Predictor-v6.zip')
SRC=BASE/'source.zip'
OLD=pathlib.Path('axera-archives/AXERA-V15-Audit.zip')
def sha(p):
 h=hashlib.sha256()
 with p.open('rb') as f:
  for b in iter(lambda:f.read(1048576),b''):h.update(b)
 return h.hexdigest()
def rows(z,p):
 with z.open(p) as f:
  yield from csv.DictReader(io.TextIOWrapper(f,encoding='utf-8-sig'))
def n(x):
 try:
  v=float(x);return v if math.isfinite(v) else None
 except (ValueError,TypeError):return None
def pos(x):return x is not None and x>0
def eq(a,b):return a is not None and b is not None and abs(a-b)<1e-7
def tick(x):
 return 1 if x<200 else 2 if x<500 else 5 if x<2000 else 10 if x<5000 else 25
ref=C.defaultdict(dict); dates=set()
with zipfile.ZipFile(REF) as z:
 for p in z.namelist():
  if '/daily/' not in p or not p.endswith('.json'):continue
  d=p[-15:-5]
  if not START<=d<=END:continue
  dates.add(d)
  for r in json.loads(z.read(p)):
   assert d not in ref[r[0]]
   ref[r[0]][d]=r
with zipfile.ZipFile(OLD) as z:
 sample=list(rows(z,'sample.csv'))
 check200=list(rows(z,'check200.csv'))
 print('locked sample', len(sample),sum(x['liquid']=='True' for x in sample),sum(x['removed']=='True' for x in sample), 'third sample',len(check200))
# per ticker summaries, no raw data output
with zipfile.ZipFile(SRC) as z:
 root=next(p.split('/')[0]+'/' for p in z.namelist() if '/data/idx/stocks.csv' in p)
 paths=set(z.namelist())
 registry={a['code']:a for a in rows(z,root+'data/idx/stocks.csv')}
 codes=sorted(registry); allstats=C.Counter(); results=[]; samplecodes={a['code'] for a in sample}; sample_stats=C.Counter()
 corporate=C.Counter(); idxcov=C.Counter(); year_stats=C.defaultdict(C.Counter)
 ref_universe=set(ref); extras=set(codes)-ref_universe
 for t in codes:
  s=C.Counter(); b=ref.get(t,{}); s['ref_rows']=len(b); s['ref_traded']=sum(r[6]>0 for r in b.values())
  p=root+'data/idx/prices/'+t+'.csv'; seen=set(); previous_close=None
  if p not in paths:s['file_missing']=1
  else:
   s['file_present']=1
   for a in rows(z,p):
    d=a['date']
    if not START<=d<=END:continue
    s['rows']+=1
    if d in seen:s['duplicates']+=1;continue
    seen.add(d)
    if d not in dates:s['off_calendar']+=1
    o,h,l,c,v,prev,frb,frs,freq,value=[n(a.get(k)) for k in ('open','high','low','close','volume','previous','foreign_buy','foreign_sell','frequency','value')]
    traded=pos(v)
    if v is None or v<0:s['bad_volume']+=1
    if traded:
     s['traded']+=1
     if not pos(o):s['open_missing']+=1
     if not all(map(pos,(h,l,c))) or not l<=c<=h or (pos(o) and not l<=o<=h):s['bad_ohlc']+=1
     if any(x is None or x<0 for x in (frb,frs)):s['foreign_missing_invalid']+=1
     if not pos(freq):s['frequency_missing_invalid']+=1
     if not pos(value):s['value_missing_invalid']+=1
     if pos(o) and pos(previous_close):
      s['copy_den']+=1;s['copy_prev_close']+=eq(o,previous_close)
    if pos(c):previous_close=c
    r=b.get(d)
    if r is None:s['unmatched_ref']+=1; s['unmatched_traded']+=bool(traded);continue
    s['matched']+=1
    s['volume_exact']+=eq(v,r[6]);s['foreign_exact']+=eq(frb,r[10]) and eq(frs,r[9]);s['freq_exact']+=eq(freq,r[8])
    if r[6]>0:
     s['matched_ref_traded']+=1
     if traded:s['both_traded']+=1
     if all(map(pos,(h,l,c,o))):s['complete_ohlc']+=1
     if not pos(o):s['ref_traded_open_missing']+=1
     if not pos(r[2]):s['ref_missing_open']+=1;s['ref_missing_open_filled']+=pos(o)
     s['hlc_exact']+=all(eq(x,y) for x,y in zip((h,l,c),r[3:6]))
     for k,x,y in zip('ohlc',(o,h,l,c),r[2:6]):
      if pos(x) and pos(y):
       s[k+'_pairs']+=1;s[k+'_exact']+=eq(x,y)
       f=tick(r[1]) if pos(r[1]) else 1
       s[k+'_within_tick']+=abs(x-y)<=f+1e-8;s[k+'_gt2']+=abs(x-y)>2*f+1e-8
  s['ref_missing_rows']=len(set(b)-seen)
  s['ref_missing_traded']=sum(b[d][6]>0 for d in set(b)-seen)
  # structural availability; inspect in-window events only
  for kind in ('dividends','splits'):
   p=root+'data/corporate-actions/'+kind+'/'+t+'.csv'
   if p in paths:
    corporate[kind+'_files']+=1
    a=[r for r in rows(z,p) if START<=r.get('date','')<=END]
    corporate[kind+'_events_in_window']+=len(a)
    corporate[kind+'_tickers_with_event']+=bool(a)
    s[kind+'_events']=len(a)
  # Yahoo candidate only: coverage of unknown IDX Open, no substitution or mismatch claim
  ypath=root+'data/yahoo/prices/'+t+'.csv'
  if ypath in paths:
   s['yahoo_file']=1
   yd={r['date']:r for r in rows(z,ypath) if START<=r['date']<=END}
   s['yahoo_rows']=len(yd)
   for d,r in b.items():
    if r[6]>0 and not pos(r[2]):
     s['yahoo_candidate_open']+=pos(n(yd.get(d,{}).get('open')))
  allstats.update(s)
  if t in samplecodes:sample_stats.update(s)
  results.append({'ticker':t,'status':registry[t]['status'],'has_delisting_date':bool(registry[t]['delisting_date']),'board_metadata_present':bool(registry[t]['board']),**s})
 # reference tickers absent from registry
 missing_ref=sorted(ref_universe-set(codes)); missing_ref_rows=sum(len(ref[t]) for t in missing_ref); missing_ref_traded=sum(r[6]>0 for t in missing_ref for r in ref[t].values())
 ind=root+'data/indices/ihsg.csv'
 if ind in paths:
  a=[r for r in rows(z,ind) if START<=r.get('date','')<=END]
  ds={r['date'] for r in a}
  idxcov.update({'rows':len(a),'unique_dates':len(ds),'matched_ref_sessions':len(ds&dates),'missing_ref_sessions':len(dates-ds),'extra_sessions':len(ds-dates)})
  idxcov['columns']=list(a[0]) if a else []
 statuses=C.Counter(x['status'] for x in registry.values())
 report={'period':[START,END],'source_commit':'e1ef9803ad139a2f9066f287bf87f5586efbd8bc','source_sha256':sha(SRC),'reference_sha256':sha(REF),'sessions':len(dates),'registry':len(codes),'registry_status':dict(statuses),'delisted_with_date':sum(x['status']=='delisted' and bool(x['delisting_date']) for x in registry.values()),'reference_tickers':len(ref),'registry_not_in_ref_count':len(extras),'reference_not_in_registry':missing_ref,'reference_not_in_registry_rows':missing_ref_rows,'reference_not_in_registry_traded':missing_ref_traded,'stock_stats':allstats,'locked_original_sample_stats':sample_stats,'sample_in_registry':len(samplecodes&set(codes)),'original_sample_liquid':sum(x['liquid']=='True' for x in sample),'original_sample_removed':sum(x['removed']=='True' for x in sample),'corporate_actions':corporate,'ihsg':idxcov,'third_source_verified_samples':0,'gate':'BLOCKED: no independent third source; no strategy evaluation'}
 fields=['ticker','status','has_delisting_date','board_metadata_present']+sorted(set().union(*(x.keys() for x in results))-{'ticker','status','has_delisting_date','board_metadata_present'})
 with (OUT/'ticker_audit.csv').open('w') as f:
  w=csv.DictWriter(f,fieldnames=fields);w.writeheader();w.writerows(results)
 (OUT/'summary.json').write_text(json.dumps(report,indent=2))
 print(json.dumps(report,indent=2))
