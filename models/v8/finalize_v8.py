"""Build coverage inventory, sensitivity metrics and integrity checks after training."""
import hashlib,json
from pathlib import Path
import pandas as pd,numpy as np
from model_v8 import NEW,ROOT,DATA,BARS,eligible,ranks,FEATURES
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
    raw=sorted((DATA/'bars').glob('*.json'))+sorted(BARS.glob('*.json'))
    raw_t={p.name.split('_')[1] for p in raw}
    fetch=pd.DataFrame(json.loads(x) for x in (NEW/'fetch_log.jsonl').read_text().splitlines())
    for _,r in fetch[fetch.status.eq('OK')].iterrows():
        p=BARS/f"psp_{r.ticker}_5m.json";assert sha(p)==r.trimmed_sha256
    inv=pd.read_csv(ROOT/'output_v7'/'historical_daily_screen.csv')[['ticker','board','status','baseline_status']]
    co=pd.read_csv(NEW/'ticker_coverage.csv')
    inv=inv.merge(co,on='ticker',how='left',validate='one_to_one')
    inv['raw_bars_available']=inv.ticker.isin(raw_t)
    inv['rows']=inv.rows.fillna(0).astype(int);inv['intraday_status']=np.select([inv.rows.gt(0),inv.raw_bars_available],['USABLE_HISTORICAL_OBSERVATIONS','RAW_NO_ELIGIBLE_OBSERVATION'],default='NO_BAR_ARCHIVE')
    inv=inv.merge(fetch[['ticker','status']].rename(columns={'status':'expanded_fetch_status'}),on='ticker',how='left',validate='one_to_one')
    inv.to_csv(NEW/'Axera-V8-Coverage.csv',index=False)
    m=json.load(open(NEW/'metrics.json'))
    m['raw_archive']={'files':len(raw),'raw_tickers':len(raw_t),'new_ok':int(fetch.status.eq('OK').sum()),'new_no_history':int(fetch.status.eq('NO_HISTORICAL_BARS').sum()),'new_attempted':len(fetch),'daily_inventory':len(inv),'daily_scored':int(inv.status.eq('WATCH_EXPERIMENTAL').sum()),'inventory_with_usable_intraday':int(inv.rows.gt(0).sum()),'inventory_with_raw_bars':int(inv.raw_bars_available.sum())}
    q=pd.read_csv(NEW/'test_predictions.csv.gz');assert not q.duplicated(['day','checkpoint','ticker']).any()
    assert q.day.min()>='2026-11-24' and q.day.max()<='2026-12-21'
    assert (q.ara<=q.valid).all()
    assert not q[q.cap_ambiguous_event].valid.any()
    assert q[q.reason.eq('unverified')].net.isna().all()
    assert q[q.reason.eq('no_fill')].net.eq(0).all()
    assert q[q.filled].net.notna().all()
    assert all((q[f]>=0).all() and (q[f]<=1).all() for f in ['v5_ara','v8_ara','v8_positive','v8_bad_fill','v8_fill_label'])
    assert (q.v8_positive<=q.v8_fill_label+1e-10).all()
    m['missing_penalty_sensitivity']={}
    for k in sorted(q.checkpoint.unique()):
        a=q[q.checkpoint.eq(k)];a=a[eligible(a)]
        m['missing_penalty_sensitivity'][str(k)]={}
        for col in ['v5_ara','v7_ev','v8_ev','v8_positive']:
            x=ranks(a,col,3)
            m['missing_penalty_sensitivity'][str(k)][col]={str(p):float(x.net.fillna(-p).mean()) for p in [.01,.03,.05]}
    (NEW/'metrics.json').write_text(json.dumps(m,indent=2))
    count=0
    for mf in ['MANIFEST.json','MANIFEST_V7.json']:
        for f,v in json.load(open(ROOT/mf)).items():
            assert sha(ROOT/f)==v['sha256'],f'Baseline changed: {f}'
            count+=1
    print('INTEGRITY',count,'prior manifest files verified',len(fetch),'fetch log rows',len(q),'test observations')
    print('inventory',m['raw_archive'],'coverage',m['coverage'])
if __name__=='__main__':main()
