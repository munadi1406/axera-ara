import subprocess,concurrent.futures as cf,csv,json,pathlib
def fetch(t):
 p=pathlib.Path('y')/(t+'.json')
 if p.exists():return
 for host in ['query1','query2']:
  url=f'https://{host}.finance.yahoo.com/v8/finance/chart/{t}.JK?period1=1698598800&period2=1798477200&interval=1d&events=div%2Csplits%2CcapitalGains'
  a=subprocess.run(['curl','-sSL','--max-time','25','-A','Mozilla/5.0',url],capture_output=True).stdout
  try:
   q=json.loads(a)['chart']['result'][0]
   assert q['meta']['symbol']==t+'.JK'
   p.write_bytes(a);print(t,len(q['timestamp']),flush=True);return
  except Exception:pass
 print(t,'ERR',a[:100],flush=True)
pathlib.Path('y').mkdir(exist_ok=True)
with cf.ThreadPoolExecutor(10) as pool:list(pool.map(fetch,[r['code'] for r in csv.DictReader(open('sample.csv'))]))
