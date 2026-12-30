import os,sys,json,hashlib
from pathlib import Path
import numpy as np,pandas as pd
root=Path(__file__).resolve().parent
def run(src):
    sys.path.insert(0,str(src))
    import torch
    from model.kronos import Kronos,KronosTokenizer,KronosPredictor
    torch.set_num_threads(3);torch.manual_seed(121)
    tok=KronosTokenizer.from_pretrained(str(src/'weights/Kronos-Tokenizer-2k')).eval()
    model=Kronos.from_pretrained(str(src/'weights/Kronos-mini')).eval()
    pred=KronosPredictor(model,tok,device='cpu',max_context=512)
    d=pd.read_csv(root/'inputs/daily.csv.gz'); top=pd.read_csv(root/'inputs/top10.csv')
    dates=json.loads((root/'inputs/sessions.json').read_text())
    out=[];batch=[]
    for x in top.itertuples():
        i=dates.index(x.date)
        assert dates[i+1]==x.target_date
        a=d[(d.ticker==x.ticker)&(d.date<=x.date)].tail(60)
        if a.date.tolist()!=dates[i-59:i+1] or (a[['open','high','low','close','volume','value']]<=0).any().any() or not (a.previous.values[1:]==a.close.values[:-1]).all() or not a.close.between(a.low,a.high).all():continue
        batch.append((x,a.reset_index(drop=True)))
    print('eligible',len(batch),flush=True)
    for i in range(0,len(batch),16):
        b=batch[i:i+16]
        with torch.inference_mode():
            forecasts=pred.predict_batch(df_list=[a[['open','high','low','close','volume','value']].rename(columns={'value':'amount'}) for _,a in b],x_timestamp_list=[pd.to_datetime(a.date)+pd.Timedelta(hours=9) for _,a in b],y_timestamp_list=[pd.Series([pd.Timestamp(x.target_date+' 09:00')]) for x,a in b],pred_len=1,T=1,top_p=.9,sample_count=5,verbose=False)
        for (x,a),p in zip(b,forecasts,strict=True):
            out.append([x.target_date,x.ticker,p.close.iloc[0]/a.close.iloc[-1]-1,p.high.iloc[0]/a.close.iloc[-1]-1])
    pd.DataFrame(out,columns=['target_date','ticker','kret','khigh']).to_csv(root/'inputs/kronos.csv',index=False)
    files=[src/'model/kronos.py',src/'model/module.py']+list((src/'weights').glob('*/*'))
    (root/'inputs/kronos_hashes.json').write_text(json.dumps({str(f.relative_to(src)):hashlib.sha256(f.read_bytes()).hexdigest() for f in files},indent=2))
if __name__=='__main__':run(Path(sys.argv[1]).resolve())
