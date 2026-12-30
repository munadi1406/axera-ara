import unittest
from rank import F,GROUPS,R,K
from prepare import audit
from evaluate import top
import pandas as pd,numpy as np,lightgbm as lgb
class Tests(unittest.TestCase):
    def test_labels(self):
        a=pd.DataFrame(dict(close=[402]*6+[199]*2,cap_next=[500]*6+[268]*2,next_high=[500,498,505,500,500,500,268,267],next_volume=[1,1,1,0,1,1,1,1],next_previous=[402]*4+[300,402,199,199],next_close=[401]*6+[198,198],next_low=[390]*6+[197,197],next_date=[1]*5+[2,1,1],target_date=[1]*8))
        # 402 * 1.25 = 502.5. Tick at reference gives 502, tick at cap gives 500.
        z=audit(a)
        self.assertEqual(z.reason.tolist(),['rounding','ok','above_cap']+['reference_or_missing']*3+['ok','ok'])
        self.assertEqual(z.hit.tolist(),[0]*6+[1,0])
    def test_feature_contract(self):
        self.assertEqual(len(F),len(set(F)))
        self.assertFalse(any(f.startswith('next_') or f in ['hit','reason','valid','ara','target_date'] for f in F))
        for j in (1,2,3):
            self.assertEqual(lgb.Booster(model_file=str(R/f'fold{j}.txt')).feature_name(),F)
    def test_ties(self):
        d=pd.DataFrame(dict(target_date=[1,1,2],ticker=['B','A','X'],score=[.1,.1,.2]))
        self.assertEqual(top(d,'score',1).ticker.tolist(),['A','X'])
    def test_output(self):
        d=pd.read_csv(R/'predictions.csv.gz')
        self.assertFalse(d.duplicated(K).any())
        self.assertTrue((d.date<d.target_date).all())
        self.assertEqual(d.groupby('fold').target_date.nunique().tolist(),[20]*3)
        self.assertTrue(d.loc[d.reason!='ok','hit'].eq(0).all())
        self.assertTrue(np.allclose(d.V9[d.fold==1],d.V9_walk[d.fold==1]))
        for col in ['V3','V4','V9','V9_walk']:
            self.assertEqual(len(top(d,col,3)),180)
    def test_ablation(self):
        tab=pd.read_csv(R/'Axera-V9-Backtest.csv')
        self.assertEqual(set(tab.model),{'V3','V4','V9','V9_walk'}|{'without_'+g for g in GROUPS})
        self.assertEqual(set(pd.read_csv(R/'features.csv').feature),set(F))
if __name__=='__main__': unittest.main()
