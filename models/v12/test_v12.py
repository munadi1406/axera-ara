from v12 import *
import unittest
class Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.x=dataset()
        cls.q=pd.read_csv(R/'predictions.csv')
    def test_labels(self):
        self.assertTrue(self.x.loc[self.x.valid,['up3','up5','up10','up15']].diff(axis=1).iloc[:,1:].le(0).all().all())
    def test_future(self):
        t=self.x.iloc[:200];q=self.x.iloc[200:210]
        with self.assertRaises(AssertionError):predict(self.x,q,F)
        np.testing.assert_allclose(predict(t,q,F+EXTRA+KR),predict(t,q.assign(hit=0,up3=0,up5=0,up10=0,ara=0,down3=0),F+EXTRA+KR))
    def test_threshold(self):
        a=self.q[self.q.selected]
        self.assertFalse(a.risk.any())
        self.assertTrue(a.utility.ge(a.threshold).all())
        self.assertTrue(a.groupby('target_date').size().le(3).all())
    def test_monotone(self):
        for f in ['base','anom','full']:
            self.assertTrue((np.diff(self.q[[f+'_'+i for i in TARGET[:5]]],axis=1)<=0).all())
    def test_kronos(self):
        k=pd.read_csv(I/'kronos.csv')
        self.assertEqual(len(k),27)
        self.assertFalse(k.duplicated(['target_date','ticker']).any())
        self.assertTrue(k.khigh.ge(k.kret).all())
        self.assertEqual(self.x.available.sum(),len(k))
    def test_baseline(self):
        b=pd.read_csv(I/'v11.csv')
        old=set(map(tuple,b.loc[b.V11,['target_date','ticker']].values))
        q=self.q
        self.assertEqual(old,set(map(tuple,q.loc[q.rank_V10.le(3)&q.base_ara.ge(.15)&~q.risk&~q.weak_close,['target_date','ticker']].values)))
    def test_open(self):
        d=pd.read_csv(R/'opening.csv')
        self.assertEqual(len(d),45)
        self.assertEqual(d['first'].notna().sum(),26)
        self.assertTrue((~d.already_up|d.up5.eq(1)).all())
if __name__=='__main__':unittest.main()
