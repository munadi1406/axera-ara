"""Versioned pre-session forecast and post-close paired evaluation. Research only."""
import argparse,hashlib,json,os
from datetime import date,datetime,time
from zoneinfo import ZoneInfo
from pathlib import Path
import pandas as pd
from model import DATA,OUT,COLS
from model_v4 import MODEL
Z=ZoneInfo('Asia/Makassar')
LEDGER=OUT/'ledger_v4'
def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()
def write_new(path,data):
    # Exclusive creation prevents silent revisions.
    with path.open('xb') as f:f.write(data);f.flush();os.fsync(f.fileno())
def body(o): return (json.dumps(o,indent=2,ensure_ascii=False)+'\n').encode()
def freeze(target,now,verify_calendar):
    if not verify_calendar:raise ValueError('Verify official IDX next trading date, then pass --calendar-verified')
    source=OUT/'screen_v4_latest.csv';d=pd.read_csv(source)
    dates=set(d.date.dropna().astype(str));assert len(dates)==1,'Mixed feature dates'
    asof=date.fromisoformat(next(iter(dates))[:10])
    if not (asof<target and (now.date()<target or now.date()==target and now.time()<time(9,45))):
        raise ValueError('Forecast can only be frozen before pre-opening, WITA')
    if target.weekday()>=5:raise ValueError('Non-weekday')
    # Must use latest known trading date, not archived output.
    calendar=json.loads((DATA/'sessions.json').read_text())
    assert str(asof)==calendar[-1],'Stale output: rescore latest session'
    assert target>date.fromisoformat(calendar[-1])
    assert d.ticker.is_unique
    v3ref=OUT/'v3_reference'/'forecast_2026-12-29.csv'
    v3meta=v3ref.with_suffix('.json')
    m={'target_date':str(target),'as_of':str(asof),'created_at_wita':now.isoformat(),'v4_model_sha256':sha(MODEL),'v3_model_sha256':sha(OUT/'v3_reference'/'daily_model.joblib'),'scope':'research only, no broker or live execution','official_calendar_checked_by_operator':True}
    # One frozen model pair per prospective cohort. Start a new version folder for refits.
    for old_meta in LEDGER.glob('forecast_*.json'):
        prev_m=json.loads(old_meta.read_text())
        assert prev_m['v4_model_sha256']==m['v4_model_sha256'] and prev_m['v3_model_sha256']==m['v3_model_sha256'], 'Model changed; start new cohort'
    if target==date(2026,12,29):
        prev=json.loads(v3meta.read_text())
        assert sha(v3ref)==prev['sha256'],'V3 baseline file changed'
        r=pd.read_csv(v3ref)
        common=d.merge(r[['ticker','ara_p']],on='ticker',validate='one_to_one')
        assert len(common)==len(d)==len(r)
        assert ((common.v3_ara_p-common.ara_p).abs().fillna(0)<1e-12).all()
        assert common.v3_ara_p.isna().eq(common.ara_p.isna()).all()
        m['v3_original_forecast_sha256']=sha(v3ref)
    d.insert(0,'target_date',str(target));b=d.to_csv(index=False).encode()
    m['sha256']=hashlib.sha256(b).hexdigest()
    p=LEDGER/f'forecast_{target}.csv';j=p.with_suffix('.json')
    assert not p.exists() and not j.exists(),'Frozen forecast already exists'
    write_new(p,b);write_new(j,body(m));return m
def evaluate_day(target,now):
    if not (now.date()>target or now.date()==target and now.time()>=time(17,0)):raise ValueError('Wait until completed session')
    p=LEDGER/f'forecast_{target}.csv';j=p.with_suffix('.json');m=json.loads(j.read_text())
    assert sha(p)==m['sha256'],'Frozen forecast modified'
    daily=DATA/'daily'/f'{target}.json'
    assert daily.exists(),'Completed official target summary not available'
    a=pd.read_csv(p);d=pd.DataFrame(json.loads(daily.read_text()),columns=COLS)
    assert d.ticker.is_unique
    z=a.merge(d[['ticker','previous','high','volume']],on='ticker',how='left',validate='one_to_one')
    z['verified']=z.status.str.startswith('SCORED')&z.close.eq(z.previous)&z.volume.notna()&((z.high<=z.cap_next)|(z.volume==0))
    z['hit']=z.verified&z.high.eq(z.cap_next)&z.volume.gt(0)
    out={'target_date':str(target),'forecast_sha256':m['sha256'],'summary_sha256':sha(daily),'scope':'touch of ARA, not a realized return','universes':{}}
    z=z[z.v4_ara_p.notna()&z.v3_ara_p.notna()]
    for name,g in [('broad',z),('mid_liquid',z[z.tier.isin(['MID','LIQUID'])]),('liquid',z[z.tier.eq('LIQUID')])]:
        v={'candidates':len(g),'verified':int(g.verified.sum()),'actual_hits':int(g.hit.sum())}
        for k,col in [('v3','v3_ara_p'),('v4','v4_ara_p')]:
            v[k]={}
            for n in [1,3,5,10]:
                pick=g.sort_values([col,'ticker'],ascending=[False,True]).head(n)
                v[k][str(n)]={'picks':len(pick),'verified':int(pick.verified.sum()),'hits':int(pick.hit.sum()),'hit_tickers':list(pick.loc[pick.hit,'ticker'])}
        out['universes'][name]=v
    write_new(LEDGER/f'result_{target}.json',body(out));return out
def report():
    rs=[]
    pairs=set()
    for p in sorted(LEDGER.glob('result_*.json')):
        r=json.loads(p.read_text());target=r['target_date']
        f=LEDGER/f'forecast_{target}.csv';m=json.loads(f.with_suffix('.json').read_text())
        assert sha(f)==m['sha256']==r['forecast_sha256'],'Forecast/result provenance mismatch'
        pairs.add((m['v3_model_sha256'],m['v4_model_sha256']))
        rs.append(r)
    assert len(pairs)<=1,'Mixed model cohort'
    results={'completed_sessions':len(rs),'promotion':'PENDING_MINIMUM_30_SESSIONS','universes':{}}
    for univ in ['broad','mid_liquid','liquid']:
        r={}
        for mod in ['v3','v4']:
            r[mod]={}
            for k in ['1','3','5','10']:
                n=sum(d['universes'][univ][mod][k]['picks'] for d in rs)
                h=sum(d['universes'][univ][mod][k]['hits'] for d in rs)
                r[mod][k]={'picks':n,'hits':h,'precision':h/n if n else None}
        results['universes'][univ]=r
    if len(rs)>=30:
        # Fixed prospective promotion rule, requires improvement broad and non-inferiority on more liquid stocks.
        b=results['universes']['broad'];l=results['universes']['mid_liquid']
        # Session-level signed paired bootstrap checks Top3 and Top10 independently.
        import numpy as np
        rng=np.random.default_rng(42);delta={}
        for k in ['3','10']:
            ds=np.array([d['universes']['broad']['v4'][k]['hits']-d['universes']['broad']['v3'][k]['hits'] for d in rs])
            sim=ds[rng.integers(0,len(ds),(10000,len(ds)))].sum(axis=1)
            delta[k]={'observed':int(ds.sum()),'ci95':np.quantile(sim,[.025,.975]).tolist()}
        results['delta']=delta
        good=delta['3']['ci95'][0]>0 and delta['10']['observed']>=0 and l['v4']['3']['hits']>=l['v3']['3']['hits']
        results['promotion']='REVIEW_ELIGIBLE_RESEARCH_ONLY' if good else 'RETAIN_V3_BENCHMARK'
    return results
def main():
    ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('action',choices=['freeze','evaluate','report']);ap.add_argument('--target');ap.add_argument('--calendar-verified',action='store_true');args=ap.parse_args()
    LEDGER.mkdir(exist_ok=True);now=datetime.now(Z)
    if args.action=='report':r=report()
    else:
        assert args.target;target=date.fromisoformat(args.target)
        r=freeze(target,now,args.calendar_verified) if args.action=='freeze' else evaluate_day(target,now)
    print(json.dumps(r,indent=2))
if __name__=='__main__':main()
