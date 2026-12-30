from score_v10 import *
import unittest
class Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.d=read()
        cls.h=pd.read_csv(R/'replay.csv.gz',parse_dates=['date','target_date'])
        cls.x=cls.d.loc[cls.d.target_date.eq(cls.d.target_date.max()),INPUT]
    def test_no_future(self):
        with self.assertRaises(ValueError):score(self.x,self.h)
    def test_no_outcomes(self):
        with self.assertRaises(ValueError):rank_day(self.x.assign(hit=0),[])
    def test_invariance(self):
        d=self.d[self.d.target_date.isin(self.d.target_date.unique()[:4])].copy()
        old=replay(d)
        d.loc[d.target_date==d.target_date.max(),'hit']=0
        self.assertTrue(replay(d).rank_V10.equals(old.rank_V10))
    def test_locked(self):
        self.assertTrue((self.h.rank_V10.le(10)==self.h.rank_V4.le(10)).all())
    def test_weights(self):
        self.assertTrue(np.allclose(self.h[['weight_'+m for m in BASE]].sum(axis=1),1))
        self.assertTrue(np.allclose(weights([],'weak','THIN'),1/3))
    def test_replay(self):
        a=score(self.x.sample(frac=1,random_state=1),self.h[self.h.target_date<self.x.target_date.iloc[0]])
        b=self.h[self.h.target_date==self.x.target_date.iloc[0]].sort_values('rank_V10')
        self.assertEqual(a.ticker.tolist(),b.ticker.tolist())
    def test_invalid(self):
        for x in (self.x.assign(tier='?'),self.x.assign(V3=np.nan),pd.concat([self.x,self.x])):
            with self.assertRaises(ValueError):rank_day(x,[])
    def test_comparison(self):
        t=pd.read_csv(R/'Axera-V10-Backtest.csv')
        self.assertEqual(t[t['sample']=='main'].hits3.tolist()[:3],[43,42,44])
        self.assertEqual(self.h.target_date.nunique(),63)
