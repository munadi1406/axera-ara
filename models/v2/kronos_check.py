import json,os,glob,sys,time,collections as co,math
import numpy as np,pandas as pd,torch
sys.path.insert(0,os.environ['KRONOS_SOURCE'])
from model import Kronos,KronosTokenizer,KronosPredictor
torch.set_num_threads(2);torch.set_num_interop_threads(1);torch.manual_seed(42)
D=json.load(open('sessions.json')); T=sys.argv[1:];h=co.defaultdict(list)
for day in D:
 p='daily/'+day+'.json'
 if not os.path.exists(p):continue
 try:
  for row in json.load(open(p)):
   if row[0] in T:h[row[0]].append((day,row[1:]))
 except:continue
def prep(t):
 r=h[t];scale=1.;out=[]
 for i in range(len(r)-1,-1,-1):
  day,a=r[i];prev,o,hi,lo,p,v,value=a[:7]
  if p<=0:continue
  if not all(j>0 for j in [o,hi,lo]):o=hi=lo=p
  out.append([day,o*scale,hi*scale,lo*scale,p*scale,v/scale,value])
  if i:
   prev_raw=r[i-1][1][4]
   if prev_raw>0 and prev>0 and abs(prev/prev_raw-1)>.02:
    scale*=prev/prev_raw
 df=pd.DataFrame(out[::-1],columns=['date','open','high','low','close','volume','amount']);df.date=pd.to_datetime(df.date)+pd.Timedelta(hours=9)
 return df.tail(120).reset_index(drop=True)
wp=os.environ['KRONOS_WEIGHTS']+'/'
tok=KronosTokenizer.from_pretrained(wp+'Kronos-Tokenizer-base');mod=Kronos.from_pretrained(wp+'Kronos-small');tok.eval();mod.eval();pred=KronosPredictor(mod,tok,device='cpu',max_context=512);print('loaded',sum(p.numel() for p in mod.parameters()),flush=True)
out={}
for k in range(0,len(T),3):
 ts=T[k:k+3];ds=[prep(t) for t in ts]
 for t,df in zip(ts,ds):print('input',t,len(df),df.date.iloc[-1],df.close.iloc[-1],flush=True)
 # for batch common history length
 n=min(map(len,ds));ds=[df.tail(n).reset_index(drop=True) for df in ds];future=pd.Series(pd.to_datetime(['2026-12-22 09:00']))
 with torch.inference_mode():pp=pred.predict_batch(df_list=[df[['open','high','low','close','volume','amount']] for df in ds],x_timestamp_list=[df.date for df in ds],y_timestamp_list=[future]*len(ds),pred_len=1,T=1,top_p=.9,sample_count=3,verbose=False)
 for t,df,p in zip(ts,ds,pp):
  row=p.iloc[0];last=df.close.iloc[-1];out[t]={'n':n,'last':float(last),'close':float(row.close),'ret':float((row.close/last-1)*100)}
  print('result',t,out[t],flush=True)
 json.dump(out,open('kronos.json','w'))
