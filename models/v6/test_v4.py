import unittest
import numpy as np,pandas as pd
from model_v4 import mixture,wilson,choose_gate,gate_stats,weights,extra_features
from model import feature
class TestV4(unittest.TestCase):
    def test_mixture(self):
        r=(np.array([.1,.2]),np.array([.3,.4]))
        np.testing.assert_allclose(mixture(r,.5),[.2,.3]);np.testing.assert_allclose(mixture(r,0),r[0])
    def test_wilson(self):
        l,h=wilson(5,10);self.assertLess(l,.5);self.assertGreater(h,.5);self.assertEqual(wilson(0,0),(0,1))
    def test_no_false_gate(self):
        q=pd.DataFrame({'target_date':pd.date_range('2025-01-01',periods=30),'tier':'LIQUID','ticker':'A','ara_p':.5,'valid':True,'ara':0})
        self.assertIsNone(choose_gate(q)[0])
    def test_thin_gate_excluded(self):
        q=pd.DataFrame({'target_date':['2025-01-01']*5,'tier':['THIN','LIQUID','MID','MID','MID'],'ticker':list('ABCDE'),'ara_p':[.99,.9,.8,.7,.6],'valid':True,'ara':[1,1,1,0,1]})
        s=gate_stats(q,.05);self.assertEqual(s['picks'],3);self.assertEqual(s['hits'],2)
    def test_recency(self):
        q=pd.DataFrame({'target_date':pd.date_range('2025-01-01',periods=200)})
        w=weights(q);self.assertGreater(w[-1],w[0]);self.assertTrue(np.all(w>=.5))
    def test_features_causal(self):
        rows=[]
        for t in ['A','B']:
            for i,d in enumerate(pd.date_range('2025-01-01',periods=65)):
                p=100+i;c=p+(i%4);rows.append(dict(ticker=t,date=d,previous=p,open=p,close=c,high=c+2,low=p-1,volume=1000+i,value=(1000+i)*c,frequency=10,foreign_buy=0,foreign_sell=0,remarks=''))
        raw=pd.DataFrame(rows).sort_values(['ticker','date']).reset_index(drop=True);b={'A':'Utama','B':'Pengembangan'}
        cutoff=pd.Timestamp('2025-02-20')
        a,f=feature(raw,b);a,f=extra_features(a,f)
        x,g=feature(raw[raw.date<=cutoff],b);x,g=extra_features(x,g)
        self.assertEqual(f,g)
        a=a[a.date<=cutoff].sort_values(['ticker','date']);x=x.sort_values(['ticker','date'])
        np.testing.assert_allclose(a[f],x[f],equal_nan=True,rtol=1e-6,atol=1e-6)
if __name__=='__main__':unittest.main()
