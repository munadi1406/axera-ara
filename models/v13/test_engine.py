from train import *
from report import stats
import unittest
class Test(unittest.TestCase):
    def setUp(self):
        self.b={j:[100,102,99,101,50000] for j in range(0,80,5)}
    def test_no_lookahead(self):
        a=signal(self.b,5,100)
        self.b[5]=[200,250,190,205,55555]
        self.assertEqual(a,signal(self.b,5,100))
    def test_deferred(self):
        self.b[5]=[100,101,95,96,60000]
        self.assertEqual(simulate(self.b,5,100,101)[0],'timeout')
    def test_collision(self):
        self.b[15]=[100,109,90,98,50000]
        self.assertEqual(simulate(self.b,5,100,101)[0],'both_stop')
    def test_entry_tp(self):
        self.b[10]=[100,110,99,101,50000]
        self.assertEqual(simulate(self.b,5,100,101)[0],'timeout')
    def test_fill(self):
        self.b[10][-1]=9999
        self.assertEqual(simulate(self.b,5,100,101)[0],'no_fill')
    def test_tp(self):
        self.b[15]=[101,108,100,107,50000]
        flag,net,entry,exit=simulate(self.b,5,100,101)
        self.assertEqual((flag,entry,exit),('tp',101,106))
        self.assertAlmostEqual(net,106*.9975/(101*1.0015)-1)
    def test_gap_stop(self):
        self.b[15]=[94,98,91,95,50000]
        self.assertEqual(simulate(self.b,5,100,101)[3],93)
    def test_missing(self):
        del self.b[20]
        self.assertTrue(np.isnan(simulate(self.b,5,100,101)[1]))
    def test_training(self):
        a=pd.DataFrame({'day':['2026-12-10']})
        with self.assertRaises(AssertionError):fit(a,'2026-12-10')
    def test_ledger(self):
        a=pd.read_csv(R/'Axera-V13-Backtest.csv')
        self.assertTrue((a.n==a.fills+a.unknown+a.no_fill).all())
        self.assertTrue((a.fills==a.tp+a.sl+a.timeout).all())
        self.assertEqual(a[a.group=='V12'].n.tolist(),[45,45,44,43])
    def test_replay(self):
        x=pd.read_csv(R/'V12-detail.csv')
        for j,model in enumerate(sorted(R.glob('model_*.joblib')),1):
            q=x[x.block==j]
            with threadpool_limits(1):p=predict(joblib.load(model),q)
            for k in ['p_win','p_pull','p_fill','p_ev']:np.testing.assert_allclose(q[k],p[k],atol=1e-10)
if __name__=='__main__':unittest.main()
