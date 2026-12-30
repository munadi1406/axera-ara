"""Rank a supplied historical EOD cross-section. Offline research only."""
import argparse,json
from pathlib import Path
import numpy as np,pandas as pd,lightgbm as lgb
from rank import F,R
def scores(d,fold=1):
    if d.empty or d.date.nunique()!=1 or d.ticker.duplicated().any() or d.ticker.isna().any():
        raise ValueError('Need a single nonempty cross-section with distinct tickers')
    cutoff={1:'2026-09-28',2:'2026-10-26',3:'2026-11-23'}[fold]
    if pd.Timestamp(d.date.iloc[0])<pd.Timestamp(cutoff):raise ValueError('Model not yet available for this feature date')
    m=lgb.Booster(model_file=str(R/f'fold{fold}.txt'))
    assert m.feature_name()==F
    out=d[['date','ticker','tier','close']].copy()
    out['rank_score']=m.predict(d[F].replace([np.inf,-np.inf],np.nan),num_threads=3)
    out['status']='RESEARCH_ONLY'
    return out.sort_values(['rank_score','ticker'],ascending=[False,True])
if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('input',help='Feature CSV with one completed session, matching prepare.py')
    p.add_argument('--fold',type=int,choices=[1,2,3],default=1)
    args=p.parse_args()
    print(scores(pd.read_csv(args.input),args.fold).head(10).to_csv(index=False))
