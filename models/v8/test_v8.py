import unittest
from datetime import datetime,timedelta
import numpy as np,pandas as pd
from model_v8 import sim,regular_cap,conservative_cap,ara_label,ceil_tick,floor_tick,path_features,enrich_cross,FEATURES
from orderbook_v8 import summarize
from score_v8 import run,Z
from pathlib import Path
from test_v7 import V7Tests
class Tests(unittest.TestCase):
    def x(self):return {'reference':1000,'signal_price':1000,'cap':1250}
    def r(self):return {j:np.array([1000,1050,995,1035,20000]) for j in range(610,690,5)}
    def test_fixed_tick_cap(self):
        self.assertEqual(regular_cap(199),268)
        self.assertEqual(regular_cap(499),622)
        self.assertEqual(regular_cap(1999),2495)
        self.assertEqual(regular_cap(5000),6250)
    def test_ambiguous_cap(self):
        self.assertEqual(ara_label(242,242,243,True),(False,0))
        self.assertEqual(ara_label(240,242,243,True),(True,0))
        self.assertEqual(ara_label(242,242,242,True),(True,1))
        self.assertEqual(conservative_cap(180),242)
    def test_delay(self):
        a=sim(self.r(),610,self.x());self.assertEqual(a['entry_minute'],625);self.assertEqual(a['entry'],1005)
    def test_no_same_bar_tp(self):
        r=self.r();r[630]=np.array([1000,1020,995,1005,20000])
        for k in [635,640,645,650]:r[k]=r[630]
        a=sim(r,610,self.x());self.assertEqual(a['reason'],'time')
    def test_required_participation(self):
        a=self.r();a[625][4]=9999
        self.assertEqual(sim(a,610,self.x())['reason'],'no_fill')
    def test_pending_stop(self):
        a=self.r();a[625][1]=1015;a[625][2]=995;a[625][3]=1005;a[630]=np.array([990,1000,970,975,100])
        a[635]=np.array([950,970,940,955,20000])
        b=sim(a,610,self.x());self.assertEqual(b['reason'],'stop');self.assertEqual(b['exit'],945)
    def test_stop_first(self):
        a=self.r();a[625][2]=960
        self.assertEqual(sim(a,610,self.x())['reason'],'stop')
    def test_off_tick(self):
        a=self.r();a[625][0]=1001
        self.assertEqual(sim(a,610,self.x())['reason'],'unverified')
    def test_no_candle(self):
        self.assertEqual(sim({},610,self.x())['reason'],'unverified')
    def test_cannot_chase(self):
        a=self.r();a[625]=np.array([1100,1120,1090,1110,20000])
        self.assertEqual(sim(a,610,self.x())['reason'],'no_fill')
    def test_historical_signal_cutoff(self):
        r={600:np.array([990,1000,985,995,10000]),605:np.array([995,1010,990,1000,10000]),610:np.array([1000,1250,995,1250,100000])}
        a=path_features(r,610,self.x());r[610]*=9
        self.assertEqual(a,path_features(r,610,self.x()))
    def book(self,dt,q):
        out={'ticker':'TEST','source':'authorized-fixture','feed_status':'live_operator_verified','exchange_time':dt.isoformat(),'received_at':(dt+timedelta(seconds=1)).isoformat(),'quantity_unit':'lots','bids':[[995-i*5,100+q] for i in range(5)],'asks':[[1000+i*5,100] for i in range(5)]}
        return out
    def test_depth_sequence(self):
        now=datetime(2026,12,29,10,15,tzinfo=Z);a=self.book(now-timedelta(seconds=20),0);b=self.book(now-timedelta(seconds=5),20)
        r=summarize([a,b],now,True);self.assertEqual(r['status'],'WATCH_DEPTH_RESEARCH_ONLY');self.assertEqual(r['bid_depth_change_shares'],10000);self.assertFalse(r['model_trained'])
    def test_depth_stale(self):
        now=datetime(2026,12,29,10,15,tzinfo=Z)
        self.assertEqual(summarize([self.book(now-timedelta(seconds=50),0),self.book(now-timedelta(seconds=5),0)],now,True)['status'],'WAIT_STALE_OR_INVALID_TIMESTAMP')
    def test_depth_unverified_cal(self):
        now=datetime(2026,12,29,10,15,tzinfo=Z)
        self.assertEqual(summarize([self.book(now-timedelta(seconds=20),0),self.book(now-timedelta(seconds=5),0)],now,False)['status'],'WAIT_CALENDAR_UNVERIFIED')
    def test_depth_duplicate(self):
        now=datetime(2026,12,29,10,15,tzinfo=Z);b=self.book(now-timedelta(seconds=5),0)
        self.assertEqual(summarize([b,b],now,True)['status'],'WAIT_DUPLICATE_OR_NONMONOTONIC')
    def test_depth_missing_levels(self):
        now=datetime(2026,12,29,10,15,tzinfo=Z);a=self.book(now-timedelta(seconds=20),0);a['bids']=a['bids'][:3]
        self.assertEqual(summarize([a,self.book(now-timedelta(seconds=5),0)],now,True)['status'],'WAIT_INSUFFICIENT_5_LEVELS')
    def test_small_cross_section_rejected(self):
        q=V7Tests().snap()
        for f in ['path_return','pullback','last_body','last_range','path_volatility','price_vs_ref','distance_to_opening_low','reference','signal_price','cap']:q[f]=1.
        with self.assertRaisesRegex(ValueError,'Insufficient'):run(q,datetime(2026,12,29,10,21,tzinfo=Z))
if __name__=='__main__':unittest.main()
