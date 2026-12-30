from joblib import load
import pandas as pd,numpy as np
from train import predict
for task in ['ara','up5','up10']:
    b,cols,end=load(task+'.joblib')
    assert len(cols)==51 and end=='2026-12-21'
    testframe=pd.DataFrame(np.zeros((2,len(cols))),columns=cols)
    p=predict(b,testframe)
    assert np.isfinite(p).all() and (p>=0).all() and (p<=1).all()
    print(task,len(cols),end,'OK')
m,f=load('scalp.joblib')
assert len(f)==7 and np.isfinite(m.predict_proba(pd.DataFrame(np.zeros((1,len(f))),columns=f))).all()
print('scalp OK')
