import unittest,numpy as np
from datetime import datetime
from zoneinfo import ZoneInfo
from intraday_v5 import make_features,paper,window_vol
from score_v5 import check_snapshot
Z=ZoneInfo('Asia/Makassar')
class TestV5(unittest.TestCase):
    def r(self):
        return {600:np.array([100,103,100,102,100]),605:np.array([102,104,101,103,200]),610:np.array([103,105,102,104,300]),615:np.array([104,105,103,104,200])}
    def x(self,r,k=610):return make_features(r,k,100,135,.05,.06,.01,20,[100]*10)
    def test_no_future_candles(self):
        r=self.r();a=self.x(r);r[610]=np.array([103,135,100,134,999999]);b=self.x(r)
        self.assertEqual(a,b)
    def test_already_Ara(self):
        r=self.r();r[605][1]=135;self.assertIsNone(self.x(r))
    def test_missing_candle(self):
        r=self.r();del r[605];self.assertIsNone(self.x(r))
    def test_fee_stop_first(self):
        r=self.r();x=self.x(r);r[610]=np.array([103,108,95,105,100])
        p=paper(r,610,x);self.assertTrue(p['filled']);self.assertEqual(p['reason'],'stop');self.assertLess(p['net'],0)
    def test_price_chase_no_fill(self):
        r=self.r();x=self.x(r);r[610]=np.array([115,117,114,116,100])
        self.assertEqual(paper(r,610,x)['reason'],'no_fill')
    def test_stale_and_delayed(self):
        d=datetime(2026,12,29,10,21,tzinfo=Z)
        m={'regularMarketTime':datetime(2026,12,28,16,49,tzinfo=Z).timestamp()}
        self.assertEqual(check_snapshot(m,'2026-12-29',d,620,'live_operator_verified'),'WAIT_STALE_QUOTE')
        self.assertEqual(check_snapshot(m,'2026-12-29',d,620,'delayed'),'WAIT_FEED_NOT_LIVE_VERIFIED')
        m['regularMarketTime']=datetime(2026,12,29,10,20,tzinfo=Z).timestamp()
        self.assertEqual(check_snapshot(m,'2026-12-29',d,620,'live_operator_verified'),'OK')
        m['exchangeDataDelayedBy']=15
        self.assertEqual(check_snapshot(m,'2026-12-29',d,620,'live_operator_verified'),'WAIT_SOURCE_DELAYED')
if __name__=='__main__':unittest.main()
