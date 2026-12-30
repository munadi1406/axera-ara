import unittest,numpy as np,pandas as pd
from datetime import datetime
from zoneinfo import ZoneInfo
from model_v6 import enrich,elig,risk_returns,econ_stats
from orderbook_v6 import feature
Z=ZoneInfo('Asia/Makassar')
class TestV6(unittest.TestCase):
    def test_costs(self):
        a=pd.DataFrame({'tick_pct':[.01],'distance_cap':[.1],'range':[.04],'log_value':[20.],'log_rvol':[1.],'tier':['MID'],'rvol':[2.]})
        b=enrich(a);self.assertAlmostEqual(b.cost_floor.iloc[0],.024);self.assertTrue(elig(b).iloc[0])
        b.loc[0,'tier']='THIN';self.assertFalse(elig(b).iloc[0])
    def test_unverified_not_zero(self):
        a=pd.DataFrame({'filled':[True,False,False],'reason':['tp','no_fill','unverified'],'net':[.01,np.nan,np.nan],'entry':[100.,np.nan,np.nan],'exit':[102.,np.nan,np.nan]})
        b=risk_returns(a);self.assertEqual(b.attempt_net.iloc[1],0);self.assertTrue(np.isnan(b.attempt_net.iloc[2]));self.assertLess(b.stress_net.iloc[0],b.attempt_net.iloc[0])
    def test_depth(self):
        s=dict(ticker='TEST',source='synthetic',feed_status='live_operator_verified',exchange_time='2026-12-29T10:20:00+08:00',received_at='2026-12-29T10:20:01+08:00',quantity_unit='lots',bids=[[100,200],[99,100],[98,100]],asks=[[101,100],[102,200],[103,100]])
        now=datetime(2026,12,29,10,20,10,tzinfo=Z)
        x=feature(s,now,True);self.assertEqual(x['status'],'WATCH_DEPTH_RESEARCH_ONLY');self.assertAlmostEqual(x['imbalance_1'],1/3)
        self.assertEqual(feature(s,now,False)['status'],'WAIT_CALENDAR_UNVERIFIED')
        self.assertEqual(feature(s,datetime(2026,12,29,10,21,tzinfo=Z),True)['status'],'WAIT_STALE_OR_INVALID_TIMESTAMP')
        s['asks'][0][0]=99
        with self.assertRaises(ValueError):feature(s,now,True)
    def test_no_positive_gate_empty(self):
        a=pd.DataFrame({'tier':['MID'],'distance_cap':[.1],'tick_pct':[.01],'rvol':[2.],'day':['2026-11-01'],'ticker':['TEST'],'ev':[-.01],'filled':[False],'reason':['no_fill'],'net':[np.nan],'attempt_net':[0.],'stress_net':[0.]})
        self.assertEqual(econ_stats(a,'ev',threshold=0)['picks'],0)
if __name__=='__main__':unittest.main()
