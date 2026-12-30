import unittest,copy
from recorder import *
class Test(unittest.TestCase):
 def setUp(self):
  self.s=initial();self.s['A']['signals']=['BBCA']
  self.d={'BBCA':dict(Previous=1000,OpenPrice=1000,FirstTrade=1000,Volume=2000,Low=980,High=1030,Close=1020)}
  self.o={'BBCA':{'verified':True,'withSlippage':1005}}
  self.e={'BBCA':dict(entry='CLEAR',exit='CLEAR',action='NONE',source='fixture')}
 def move(self):return step(self.s,self.d,self.o,self.e,'2027-01-04')
 def test_open_lock(self):
  day='2026-12-29';d=parse(Path('raw.json').read_bytes(),day)
  b={'BMRI':first(day,'BMRI',Path('BMRI.json').read_bytes())}
  o=observation(d,b)['BMRI'];self.assertEqual((o['buyBase'],o['withSlippage']),(3980,3990))
  for price in [None,0,3990]:
   d['BMRI']['OpenPrice']=price
   self.assertFalse(observation(d,b)['BMRI']['verified'])
 def test_higher(self):
  b={'BBCA':{'open':1005,'high':1010,'low':990}}
  x=observation(self.d,b);self.assertEqual(x['BBCA']['withSlippage'],1010)
  old={'BBCA':{'bar':{'open':995}}}
  self.assertFalse(observation(self.d,b,old)['BBCA']['verified'])
  self.assertFalse(observation(self.d,{'BBCA':None})['BBCA']['verified'])
 def test_sample(self):
  self.assertEqual(len(set(PROBE)),100);self.assertIn('BMRI',PROBE)
  self.assertEqual(summary(observation({},{t:None for t in PROBE}))['unverified_pct'],100.)
 def test_threshold(self):
  self.assertEqual(gate(20,1),'DALAM BATAS 5%');self.assertEqual(gate(19,1),'BELUM TERVALIDASI');self.assertEqual(gate(0,0),'NO_DATA')
 def test_late(self):
  before('2027-01-04T01:29:59Z',START)
  with self.assertRaises(ValueError):before('2027-01-04T01:30:00Z',START)
 def test_evidence(self):
  day='2026-12-29';d=parse(Path('raw.json').read_bytes(),day)
  b={t:first(day,t,Path(t+'.json').read_bytes()) for t in ['BBCA','BMRI','TLKM']}
  self.assertEqual([o['verified'] for o in observation(d,b).values()],[True,True,True])
  with self.assertRaises(ValueError):parse(Path('raw.json').read_bytes(),TEST)
  with self.assertRaises(ValueError):first(TEST,'BBCA',Path('BBCA.json').read_bytes())
 def test_holding(self):
  self.assertEqual(self.move()[0][4],1005)
  for _ in range(3):self.assertFalse(self.move())
  self.assertEqual(self.move()[0][4],1015)
 def test_lock(self):
  self.e['BBCA']['entry']='LOCK_ARA';self.assertEqual(self.move()[0][2],'NO_FILL')
 def test_defer(self):
  for _ in range(4):self.move()
  for status in ('LOCK_ARB','SUSPENDED'):
   self.e['BBCA']['exit']=status;self.assertEqual(self.move()[0][2],'DEFER')
 def test_missing(self):
  self.o={};self.assertEqual(self.move()[0][2],'UNVERIFIED')
 def test_signals(self):
  a=[[100,100,100,10000000,2000000000] for _ in range(50)]
  self.assertFalse(signal(a))
  a[-1]=[100,101,101,20000000,2000000000];self.assertEqual(signal(a),['A','B'])
  a[-2][2]=109;a[-1][2]=110;self.assertIn('C',signal(a))
 def test_history(self):
  h=json.loads(Path('warm.json').read_bytes());self.assertEqual(len(h),49);self.assertEqual(h[-1][0],'2026-12-29')
if __name__=='__main__':unittest.main()
