import pandas as pd, json,random
from pathlib import Path
files=sorted(Path('../v8/axera_v8/data/daily').glob('20*.json'))
df=pd.DataFrame([(p.stem,*r) for p in files if '2023-10-30'<=p.stem<='2026-12-28' for r in json.load(p.open())],columns='date code prev o h l c vol value n fb fs remark'.split())
df['med']=df.groupby('code').value.transform(lambda v:v.rolling(20).median())
g=df.groupby('code').agg(last=('date','max'),first=('date','min'),liq=('med','max'),active=('vol','max'))
if __name__=='__main__':
 print(df.shape,df.date.nunique(),df.duplicated(['date','code']).sum());print(g[g['last']<'2026-12-28'].to_string()); print(df.groupby(df.remark.str[2]).size())
