"""Archive a pre-market forecast before target session, then score it after close."""
import argparse,hashlib,json
from datetime import datetime,date
from zoneinfo import ZoneInfo
from pathlib import Path
import pandas as pd
from model import DATA,OUT,COLS
Z=ZoneInfo('Asia/Makassar'); LEDGER=OUT/'ledger'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('action',choices=['freeze','evaluate']);p.add_argument('--target',required=True);a=p.parse_args()
    target=date.fromisoformat(a.target);now=datetime.now(Z)
    LEDGER.mkdir(exist_ok=True)
    path=LEDGER/f'forecast_{a.target}.csv';meta=path.with_suffix('.json')
    if a.action=='freeze':
        source=OUT/'screen_latest.csv';f=pd.read_csv(source);asof=date.fromisoformat(str(f.date.dropna().max())[:10])
        assert asof<target and (now.date()<target or (now.date()==target and now.hour<10)), 'Cannot create historical prospective forecast'
        assert not path.exists() and not meta.exists(), 'Ledger entry already exists, no replacement'
        f.insert(0,'target_date',a.target);f.to_csv(path,index=False)
        meta.write_text(json.dumps({'target_date':a.target,'as_of':str(asof),'created_at_wita':now.isoformat(),'sha256':sha(path),'model_sha256':sha(OUT/'daily_model.joblib'),'scope':'research, not trade signal'},indent=2))
        print(meta.read_text())
    else:
        m=json.loads(meta.read_text());assert sha(path)==m['sha256'],'Forecast modified'
        assert now.date()>target or (now.date()==target and now.hour>=17), 'Wait until after close'
        a1=pd.read_csv(path);r=pd.DataFrame(json.load(open(DATA/'daily'/f'{a.target}.json')),columns=COLS)
        z=a1.merge(r[['ticker','previous','high','volume']],on='ticker',how='left')
        z['verified']=z.status.str.startswith('SCORED')&z.close.eq(z.previous)&z.volume.notna()&((z.high<=z.cap_next)|(z.volume==0))
        z['hit']=z.verified&z.high.eq(z.cap_next)&(z.volume>0)
        report={}
        for name,group in [('broad',z[z.status.str.startswith('SCORED')]),('liquid',z[z.status.eq('SCORED_LIQUID')])]:
            report[name]={'total':len(group),'verified':int(group.verified.sum()),'all_hits':int(group.hit.sum()),'top':{}}
            for k in [1,3,5,10,20]:
                g=group.sort_values('ara_p',ascending=False).head(k);report[name]['top'][k]={'picks':len(g),'verified':int(g.verified.sum()),'hits':int(g.hit.sum()),'tickers':list(g.loc[g.hit,'ticker'])}
        rpath=LEDGER/f'result_{a.target}.json';assert not rpath.exists(),'Result already recorded'
        rpath.write_text(json.dumps(report,indent=2));print(rpath.read_text())
if __name__=='__main__':main()
