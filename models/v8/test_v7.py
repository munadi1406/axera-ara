import unittest
from datetime import datetime,timedelta
import numpy as np,pandas as pd
from model_v7 import simulate,monotone,eligible,F7
from score_v7 import validate,Z
class V7Tests(unittest.TestCase):
    def test_delay_uses_future_open(self):
        r={j:np.array([1000,1050,995,1035,10000]) for j in range(610,685,5)}
        x=simulate(r,610,{'signal_price':1000,'cap':1250})
        self.assertEqual(x['entry_minute'],625);self.assertEqual(x['entry'],1005)
        self.assertTrue(x['filled'])
    def test_no_signal_candle_execution(self):
        r={610:np.array([1000,1050,995,1035,10000])}
        self.assertEqual(simulate(r,610,{'signal_price':1000,'cap':1250})['reason'],'unverified')
    def test_cap_no_fill(self):
        r={625:np.array([1250,1250,1250,1250,200])}
        self.assertEqual(simulate(r,610,{'signal_price':1250,'cap':1250})['reason'],'no_fill')
    def test_stop_first(self):
        r={625:np.array([1000,1050,960,1010,2000])}
        a=simulate(r,610,{'signal_price':1000,'cap':1250});self.assertEqual(a['reason'],'stop');self.assertLess(a['net'],0)
    def test_zero_volume(self):
        r={625:np.array([1000,1050,960,1010,0])}
        self.assertEqual(simulate(r,610,{'signal_price':1000,'cap':1250})['reason'],'no_fill')
    def test_gap_no_chase(self):
        r={625:np.array([1100,1140,1090,1110,5000])}
        self.assertEqual(simulate(r,610,{'signal_price':1000,'cap':1250})['reason'],'no_fill')
    def test_monotone(self):
        d={f'{p}{k}_p':[v] for p in ['hit','close'] for k,v in zip([5,10,15,20],[.4,.6,.3,.5])}
        d['trap_p']=[.7];d=monotone(pd.DataFrame(d))
        self.assertEqual(d.hit10_p.iloc[0],.4);self.assertEqual(d.hit20_p.iloc[0],.3);self.assertEqual(d.trap_p.iloc[0],.4)
    def test_cap_probability(self):
        d={f'{p}{k}_p':[.1] for p in ['hit','close'] for k in [5,10,15,20]}
        d.update(trap_p=[.02],close=[10000],cap_next=[11975]);d=monotone(pd.DataFrame(d))
        self.assertEqual(d.hit20_p.iloc[0],0);self.assertEqual(d.close20_p.iloc[0],0)
    def test_eligible(self):
        q=pd.DataFrame({'tier':['THIN','MID','LIQUID'],'distance_cap':[.1]*3,'tick_pct':[.005]*3,'vwap_dist':[.02,-.02,.02],'rvol':[2]*3})
        self.assertEqual(eligible(q).tolist(),[False,False,True])
    def snap(self):
        a={f:0. for f in F7};a.update(ticker='TEST',checkpoint=610,source='fixture',regular_session_verified=True,feed_status='DELAYED_10MIN',data_timestamp='2026-12-29T10:10:00+08:00',observed_at='2026-12-29T10:20:00+08:00',tier='MID')
        return pd.DataFrame([a])
    def test_fresh_hypothetical(self):
        self.assertEqual(validate(self.snap(),datetime(2026,12,29,10,21,tzinfo=Z)),610)
    def test_stale_rejected(self):
        with self.assertRaises(ValueError):validate(self.snap(),datetime(2026,12,29,10,40,tzinfo=Z))
    def test_future_rejected(self):
        with self.assertRaises(ValueError):validate(self.snap(),datetime(2026,12,29,10,15,tzinfo=Z))
    def test_unverified_rejected(self):
        a=self.snap();a['feed_status']='UNKNOWN'
        with self.assertRaises(ValueError):validate(a,datetime(2026,12,29,10,21,tzinfo=Z))
    def test_unverified_session(self):
        a=self.snap();a['regular_session_verified']=False
        with self.assertRaises(ValueError):validate(a,datetime(2026,12,29,10,21,tzinfo=Z))
    def test_timezone_rejected(self):
        a=self.snap();a['data_timestamp']='2026-12-29T10:10:00'
        with self.assertRaises(ValueError):validate(a,datetime(2026,12,29,10,21,tzinfo=Z))
if __name__=='__main__':unittest.main()
