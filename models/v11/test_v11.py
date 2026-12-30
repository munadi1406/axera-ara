from daily import *
from flow import inspect
import unittest
class Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.top=pd.read_csv(I/'top10.csv');cls.d=pd.read_csv(I/'daily.csv.gz')
        cls.x=features(cls.top,cls.d)
    def test_future(self):
        dt=self.x.date.unique()[30]
        d=self.d.copy()
        d.loc[d.date>dt,'close']=0
        z=features(self.top,d)
        sel=self.x.date<=dt
        pd.testing.assert_frame_equal(self.x.loc[sel,F],z.loc[sel,F])
    def test_label_isolation(self):
        x=self.x;day=sorted(x.target_date.unique())[30]
        t=x[x.target_date<day];q=x[x.target_date==day]
        np.testing.assert_allclose(score(t,q),score(t,q.assign(hit=1-q.hit)))
        with self.assertRaises(ValueError):score(x,q)
    def test_warm(self):
        self.assertTrue(np.isnan(score(self.x.iloc[:190],self.x.tail(10))).all())
    def test_rules(self):
        x=pd.read_csv(R/'decisions.csv')
        self.assertFalse(x[x.V11].risk.any())
        self.assertTrue(x[x.V11].score.ge(.15).all())
        self.assertTrue(x.groupby('target_date').size().eq(3).all())
        self.assertFalse(x[x.V11].weak_close.any())
    def test_counts(self):
        s=pd.read_csv(R/'Axera-V11-Backtest.csv')
        self.assertTrue((s.hits+s.missed==np.where(s.period=='main',20,1)).all())
        z=pd.read_csv(R/'intraday.csv')
        self.assertTrue((z.fills+z.no_fill+z.unknown==z.n).all())
    def test_flow(self):
        self.assertEqual(inspect({})['status'],'WAIT_UNVERIFIED')
        def time(n):return f'2026-12-29T10:20:{n:02d}+08:00'
        def base(n):return dict(ticker='TEST',source='synthetic',exchange_time=time(n),received_at=time(n))
        b=[dict(**base(n),feed_status='live_operator_verified',quantity_unit='shares',bids=[[100-i,100] for i in range(5)],asks=[[101+i,200] for i in range(5)]) for n in [1,10]]
        t=[dict(**base(n),id=str(n),aggressor=s,shares=v) for n,s,v in [(2,'BUY',300),(3,'SELL',100)]]
        a=dict(books=b,trades=t,authorized=True,calendar_verified=True,complete_window=True,aggressor_verified=True,as_of=time(11))
        self.assertEqual(inspect(a)['trade_imbalance'],.5)
        self.assertEqual(inspect(dict(a,as_of=time(45)))['status'],'WAIT_UNVERIFIED')
        t[1]['id']=t[0]['id']
        self.assertEqual(inspect(a)['status'],'WAIT_UNVERIFIED')
if __name__=='__main__':unittest.main()
