"""Optional independent Kronos experiment; requires locally authorized weights and repo."""
from pathlib import Path
import argparse,json,sys,os
from collections import defaultdict
import pandas as pd
DATA=Path(__file__).resolve().parent / "data"
def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--as-of',required=True);p.add_argument('--target-date',required=True);p.add_argument('--source',required=True);p.add_argument('--weights',required=True);p.add_argument('--samples',type=int,default=20);p.add_argument('tickers',nargs='+');a=p.parse_args()
    assert a.target_date>a.as_of and a.samples>=3
    sys.path.insert(0,a.source)
    import torch
    from model import Kronos,KronosTokenizer,KronosPredictor
    torch.manual_seed(42);torch.set_num_threads(2)
    h=defaultdict(list)
    for f in sorted((DATA/'daily').glob('*.json')):
        if f.stem>a.as_of:break
        for r in json.load(open(f)):
            if r[0] in a.tickers:h[r[0]].append((f.stem,r))
    tok=KronosTokenizer.from_pretrained(os.path.join(a.weights,'Kronos-Tokenizer-base'))
    mod=Kronos.from_pretrained(os.path.join(a.weights,'Kronos-small'));mod.eval();tok.eval()
    pred=KronosPredictor(mod,tok,device='cpu',max_context=512)
    out={}
    for t in a.tickers:
        rows=h[t][-120:];arr=[]
        # Reject discontinuity/corporate-action histories rather than fabricate adjusted data.
        if len(rows)<120 or rows[-1][0]!=a.as_of or any(rows[i][1][1]!=rows[i-1][1][5] for i in range(1,len(rows))):
            out[t]={'status':'WATCH_INSUFFICIENT_OR_REFERENCE_CHANGE'};continue
        for day,r in rows:
            op,hi,lo,c,v,value=r[2:8]
            if min(op,hi,lo,c)<=0:break
            arr.append([pd.Timestamp(day)+pd.Timedelta(hours=9),op,hi,lo,c,v,value])
        if len(arr)!=120:out[t]={'status':'WATCH_MISSING_OHLC'};continue
        df=pd.DataFrame(arr,columns=['date','open','high','low','close','volume','amount'])
        with torch.inference_mode():
            q=pred.predict_batch(df_list=[df[['open','high','low','close','volume','amount']]],x_timestamp_list=[df.date],y_timestamp_list=[pd.Series(pd.to_datetime([a.target_date+' 09:00']))],pred_len=1,T=1,top_p=.9,sample_count=a.samples,verbose=False)[0]
        out[t]={'status':'EXPERIMENT_ONLY','as_of':a.as_of,'target':a.target_date,'forecast_close':float(q.iloc[0].close),'return':float(q.iloc[0].close/df.close.iloc[-1]-1),'samples':a.samples}
    print(json.dumps(out,indent=2))
if __name__=='__main__':main()
