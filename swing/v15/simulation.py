import tempfile,os,sys,shutil,unittest
from unittest.mock import patch
import recorder as r
from recorder import Path,dt,TZ,json,TEST,START
class Flow(unittest.TestCase):
 def test_dry(self):
  start=Path.cwd()
  def get(url):
   if 'GetIndex' in url:raise ValueError('simulated missing index')
   if 'GetStock' in url:
    a=json.loads((start/'raw.json').read_bytes())
    for row in a['data']:row['Date']=day+'T00:00:00'
    return r.raw(a)
   t=url.split('chart/')[1].split('.')[0]
   if t not in ['BMRI','BBCA','TLKM']:raise ValueError('test absent bar')
   b=json.loads((start/(t+'.json')).read_bytes())
   b['chart']['result'][0]['timestamp'][0]=r.yahoo(day,t)[1];return r.raw(b)
  with tempfile.TemporaryDirectory() as tmp:
   try:
    os.chdir(tmp)
    shutil.copy(start/'warm.json','.')
    prev=[]
    for day in [TEST,START]:
     for phase,h in [('open',10),('close',17)]:
      args=['recorder.py',phase]+prev
      if phase=='close':
       Path('review.json').write_bytes(r.raw(dict(day=day,calendar='fixture',references=['fixture'],events={t:dict(entry="UNKNOWN",exit="UNKNOWN",source="fixture",action="UNKNOWN") for t in r.PROBE},complete=True)))
       args+=['--morning','V15-'+day+'-open.zip','--review','review.json','--next',START if day==TEST else '2027-01-05']
      with patch.object(r,'fetch',get),patch.object(r,'now',lambda:dt.datetime.fromisoformat(day+f'T{h}:10:00+08:00')),patch.object(sys,'argv',args):r.run()
     path='V15-'+day+'-close.zip'
     if day==TEST:self.assertEqual(r.loadzip(path)['openAudit']['unverified_pct'],97)
     self.assertTrue(r.loadzip(path)['ready'])
     prev=['--prev',path,'--receipt','2026-12-30T10:15:00Z']
   finally:os.chdir(start)
if __name__=='__main__':unittest.main()
