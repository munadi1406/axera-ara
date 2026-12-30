"""Deterministic checks; run python -m unittest test_model.py."""
import unittest
import numpy as np,pandas as pd
from model import cap,feature,attach_labels,COLS
class Tests(unittest.TestCase):
    def test_caps(self):
        self.assertEqual(list(cap([10,11,50,199,200,201,500,5000,5001])),[11,14,67,268,270,250,625,6250,6000])
        self.assertEqual(list(cap([1,10,11,100,510],True)),[2,11,12,110,560])
    def fixture(self):
        dates=list(pd.date_range('2026-11-01',periods=25))
        rows=[]
        for i,x in enumerate(dates):
            rows.append(['AAAA',100,0,105,98,100,1000000,100000000,100,100,100,'-',x])
        return pd.DataFrame(rows,columns=COLS+['date']),dates
    def test_missing_preopen_kept(self):
        a,d=self.fixture();f,_=feature(a,{'AAAA':'Utama'})
        self.assertTrue(f.iloc[-1].eligible);self.assertTrue(np.isnan(f.iloc[-1].gap))
    def test_future_does_not_affect_feature(self):
        a,d=self.fixture();f,F=feature(a,{'AAAA':'Utama'})
        a.loc[24,['high','close','volume','value']]=[135,135,9000000,1000000000]
        g,_=feature(a,{'AAAA':'Utama'})
        np.testing.assert_allclose(f.loc[:23,F],g.loc[:23,F],equal_nan=True)
    def test_reference_change_unverified(self):
        a,d=self.fixture();a.loc[24,'previous']=90
        f,F=feature(a,{'AAAA':'Utama'})
        r=attach_labels(f,d)
        self.assertFalse(r.iloc[23].valid)
if __name__=='__main__':unittest.main()
