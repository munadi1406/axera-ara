from evaluate import *
import unittest
class Tests(unittest.TestCase):
    def setUp(self):
        self.a={k:[100,102,99,101,50000] for k in range(0,105,5)}
    def test_breakout(self):
        self.a[5]=[101,104,100,103,10000]
        self.assertEqual(list(signals(self.a,100))[0],('breakout',10,103))
    def test_rebound(self):
        self.a[5]=[102,102,98,99,10000]
        self.assertIn(('rebound',15,101),list(signals(self.a,100)))
    def test_mean(self):
        self.a[0]=[110,110,103,104,0];self.a[5]=[104,108,103,107,15000]
        self.assertIn(('mean_reversion',10,107),list(signals(self.a,110)))
    def test_causality(self):
        self.a[5]=[101,104,100,103,10000]
        s=list(signals(self.a,100))[0]
        self.a[10]=[10,10,10,10,0]
        self.assertEqual(s,list(signals(self.a,100))[0])
    def test_no_future_labels(self):
        with self.assertRaises(AssertionError):choose(pd.DataFrame({'day':['2026-11-10']}),'2026-11-10')
    def test_stop_first(self):
        self.a[20]=[100,110,90,100,50000]
        self.assertEqual(simulate(self.a,10,101,100,5,3,30)[0],'collision')
    def test_no_tp_first(self):
        self.a[15]=[100,110,99,100,50000]
        self.assertEqual(simulate(self.a,10,101,100,5,3,30)[0],'time')
    def test_missing(self):
        del self.a[100]
        self.assertEqual(simulate(self.a,30,101,100,5,3,60,True)[0],'unknown')
    def test_volume(self):
        self.a[15][-1]=500
        self.assertEqual(simulate(self.a,10,101,100,5,3,30),('no_fill',0.))
    def test_grid(self):
        g=pd.read_csv(R/'grid_summary.csv')
        self.assertEqual(len(g),144)
        self.assertTrue((g.fills+g.no_fill+g.unknown==g.picks).all())
        self.assertTrue((g.tp_hits+g.stops+g.timeout==g.fills).all())
    def test_split(self):
        t=pd.read_csv(R/'selection.csv')
        self.assertEqual(len(t),12);self.assertTrue((t.train_end<t.start).all())
    def test_base(self):
        from engine import simulate as base
        for stress in (False,True):
            a=simulate(self.a,15,101,100,5,3,30,stress)
            b=base(self.a,15,100,101,stress)
            self.assertEqual(a[1],b[1])
if __name__=='__main__':unittest.main()
