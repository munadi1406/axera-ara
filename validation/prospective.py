"""30-session frozen-model prospective cohort. Official EOD, research only."""
from pathlib import Path
from datetime import datetime,date,time,timedelta
from zoneinfo import ZoneInfo
import argparse,json,hashlib,os,subprocess,sys,zipfile
import pandas as pd,numpy as np
from model import ROOT,DATA,OUT,COLS,REG
from ledger_v4 import freeze,sha
from refresh import get,BASE,FIELDS,atomic
Z=ZoneInfo('Asia/Makassar')
START='2026-12-29'; BASE_DAY='2026-12-28'; GOAL=30
TRIAL=ROOT/'prospective'; TRIAL.mkdir(exist_ok=True)
BOARD=TRIAL/'boards';RESULT=TRIAL/'results';BOARD.mkdir(exist_ok=True);RESULT.mkdir(exist_ok=True)
LEDGER=OUT/'ledger_v4'
FILES=['output/v3_reference/daily_model.joblib','output/ara_v4.joblib','output/intraday_v5.joblib','output/v6_models.joblib']
MIN_COVERAGE=.95
def read(p):return json.loads(p.read_text())
def exclusive(p,x):
    b=(json.dumps(x,indent=2,ensure_ascii=False)+'\n').encode()
    with p.open('xb') as f:f.write(b);f.flush();os.fsync(f.fileno())
def check_freeze():
    config=read(TRIAL/'config.json')
    for p,h in config['models'].items():
        assert sha(ROOT/p)==h,'Frozen model changed: '+p
    for f in LEDGER.glob('forecast_*.json'):
        m=read(f);p=f.with_suffix('.csv')
        assert sha(p)==m['sha256'] and m['v3_model_sha256']==config['models'][FILES[0]] and m['v4_model_sha256']==config['models'][FILES[1]]
        target=date.fromisoformat(m['target_date']);stamp=datetime.fromisoformat(m['created_at_wita']).astimezone(Z)
        assert stamp.date()<target or stamp.date()==target and stamp.time()<time(9,45)
    return config
def profile():
    b=get(BASE+'ListedCompany/GetCompanyProfiles?start=0&length=2000')
    assert len(b['data'])==b['recordsTotal'] and len(b['data'])>=500
    return {'data':[{'Code':z['KodeEmiten'],'Name':z['NamaEmiten'],'ListingBoard':z['PapanPencatatan'],'ListingDate':z['TanggalPencatatan'],'Sector':z['Sektor']} for z in b['data']]}
def ingest(day):
    f=DATA/'daily'/f'{day}.json';sessions=read(DATA/'sessions.json')
    if f.exists():
        # Recover an interrupted ingestion only after checking the stored row schema.
        rows=read(f);assert len(rows)>=500 and len({r[0] for r in rows})==len(rows) and all(len(r)==len(FIELDS) for r in rows)
    else:
        raw=get(BASE+'TradingSummary/GetStockSummary?date='+day.replace('-','')+'&start=0&length=2000')
        rows=raw['data'];assert len(rows)==raw['recordsTotal'] and len(rows)>=500 and all(z['Date'].startswith(day) for z in rows)
        assert len({z['StockCode'] for z in rows})==len(rows)
        rows=[[z.get(k) for k in FIELDS] for z in rows]
        atomic(f,rows)
    if day not in sessions:atomic(DATA/'sessions.json',sorted(sessions+[day]))
    return f
def evaluate(day):
    f=LEDGER/f'forecast_{day}.csv';meta=read(f.with_suffix('.json'));assert sha(f)==meta['sha256']
    summary=DATA/'daily'/f'{day}.json';board=BOARD/f'{day}.json'
    d=pd.DataFrame(read(summary),columns=COLS)
    z=pd.read_csv(f).merge(d[['ticker','previous','high','volume']],on='ticker',how='left',validate='one_to_one')
    z=z[z.v4_ara_p.notna()&z.v3_ara_p.notna()].copy()
    bmap={z['Code']:z['ListingBoard'] for z in read(board)['data']} if board.exists() else {}
    z['actual_board']=z.ticker.map(bmap)
    z['verified']=z.status.str.startswith('SCORED')&z.close.eq(z.previous)&z.volume.notna()&((z.high<=z.cap_next)|(z.volume==0))&z.actual_board.eq(z.board)&z.actual_board.isin(REG)
    z['hit']=z.verified&z.high.eq(z.cap_next)&z.volume.gt(0)
    out={'day':day,'summary_sha256':sha(summary),'forecast_sha256':sha(f),'board_snapshot_sha256':sha(board) if board.exists() else None,'universes':{},'source':'IDX official end-of-day summary and same-day company profiles','scope':'ARA touch only; not trading return'}
    for name,g in [('broad',z),('mid_liquid',z[z.tier.isin(['MID','LIQUID'])]),('liquid',z[z.tier.eq('LIQUID')])]:
        q={'candidates':len(g),'verified':int(g.verified.sum()),'actual_hits':int(g.hit.sum())}
        for model,col in [('v3','v3_ara_p'),('v4','v4_ara_p')]:
            q[model]={}
            for n in (1,3,5,10):
                s=g.sort_values([col,'ticker'],ascending=[False,True]).head(n)
                q[model][str(n)]={'picks':len(s),'verified':int(s.verified.sum()),'hits':int(s.hit.sum()),'hit_tickers':s.loc[s.hit,'ticker'].tolist()}
        out['universes'][name]=q
    g=out['universes']['broad'];coverage=g['verified']/g['candidates'] if g['candidates'] else 0.
    out['verified_coverage']=coverage
    out['counted']=bool(board.exists() and coverage>=MIN_COVERAGE and all(g[m]['10']['picks']==10 and g[m]['10']['verified']>=8 for m in ('v3','v4')))
    out['reason']='VALIDATED_SESSION' if out['counted'] else 'NOT_COUNTED_INCOMPLETE_BOARD_OR_LABEL_COVERAGE'
    exclusive(RESULT/f'{day}.json',out);return out
def report():
    files=sorted(RESULT.glob('*.json'));rs=[read(p) for p in files]
    for r in rs:
        f=LEDGER/f"forecast_{r['day']}.csv"
        assert sha(f)==r['forecast_sha256'] and sha(DATA/'daily'/f"{r['day']}.json")==r['summary_sha256']
        if r['board_snapshot_sha256']:assert sha(BOARD/f"{r['day']}.json")==r['board_snapshot_sha256']
    vs=[r for r in rs if r['counted']][:GOAL]
    out={'counted_sessions':len(vs),'goal':GOAL,'evaluated_days':len(rs),'not_counted':[r['day'] for r in rs if not r['counted']],'counted_days':[r['day'] for r in vs],'latest_result':rs[-1] if rs else None,'universes':{},'promotion':'PENDING_30_VALIDATED_SESSIONS','intraday':'SEPARATE_COHORT_REQUIRES_VERIFIED_INTRADAY','orderbook':'NOT_AVAILABLE'}
    for u in ['broad','mid_liquid','liquid']:
        out['universes'][u]={}
        for m in ['v3','v4']:
            out['universes'][u][m]={}
            for k in ['1','3','5','10']:
                p=sum(x['universes'][u][m][k]['picks'] for x in vs);h=sum(x['universes'][u][m][k]['hits'] for x in vs);v=sum(x['universes'][u][m][k]['verified'] for x in vs)
                out['universes'][u][m][k]={'picks':p,'hits':h,'verified':v,'precision':h/p if p else None}
    if len(vs)>=GOAL:
        rng=np.random.default_rng(42);delta={}
        for k in ['3','10']:
            x=np.array([r['universes']['broad']['v4'][k]['hits']-r['universes']['broad']['v3'][k]['hits'] for r in vs])
            ix=(rng.integers(0,len(x),(5000,int(np.ceil(len(x)/5)),1))+np.arange(5))%len(x)
            bs=x[ix.reshape(5000,-1)[:,:len(x)]].sum(1)
            delta[k]={'hits_diff':int(x.sum()),'ci95_block_bootstrap':np.quantile(bs,[.025,.975]).tolist()}
        out['delta']=delta
        l=out['universes']['mid_liquid'];good=delta['3']['ci95_block_bootstrap'][0]>0 and delta['10']['hits_diff']>=0 and l['v4']['3']['hits']>=l['v3']['3']['hits']
        out['promotion']='REVIEW_V4_RESEARCH_ONLY' if good else 'RETAIN_V3_BENCHMARK'
    return out
def run():
    config=check_freeze();now=datetime.now(Z);today=now.date().isoformat();assert now.time()>=time(17,0),'Wait until after completed session'
    plan=read(TRIAL/'calendar.json');days=plan['trading_dates']
    out=report()
    if out['counted_sessions']>=GOAL:return out
    if today not in days:return {'status':'SKIP_NON_TRADING_DAY','report':out}
    # Catch up completed EOD inputs only, never create missed historical forecasts.
    for d in days:
        if d>today:break
        ingest(d)
    # Snapshot board only on current day. Never pretend a later board profile is historical.
    bp=BOARD/f'{today}.json'
    if not bp.exists():
        b=profile();exclusive(bp,b)
        atomic(DATA/'board_2026-12-28.json',b)
        atomic(DATA/'board_current_metadata.json',{'fetched_at':now.isoformat(),'source':'IDX official company profiles','historical_board_unverified':True})
    else:
        atomic(DATA/'board_2026-12-28.json',read(bp))
    for f in sorted(LEDGER.glob('forecast_*.json')):
        d=read(f)['target_date']
        if d<=today and (DATA/'daily'/f'{d}.json').exists() and not (RESULT/f'{d}.json').exists():evaluate(d)
    final=report()
    if final['counted_sessions']<GOAL:
        nxt=next((d for d in days if d>today),None)
        assert nxt,'Calendar must be extended from official source'
        fp=LEDGER/f'forecast_{nxt}.csv'
        if not fp.exists():
            env={**os.environ,'OMP_NUM_THREADS':'4','OPENBLAS_NUM_THREADS':'2'}
            subprocess.run([sys.executable,'model_v4.py','--score-only'],cwd=ROOT,env=env,check=True)
            freeze(date.fromisoformat(nxt),datetime.now(Z),True)
        final['next_forecast']=nxt;final['next_forecast_sha256']=sha(fp)
    final['status']='COMPLETED_TRIAL' if final['counted_sessions']>=GOAL else 'RUN_OK'
    return final
def save_checkpoint(path):
    # Complete incremental state; original V6 bundle remains immutable.
    files=[ROOT/'prospective.py',TRIAL/'config.json',TRIAL/'calendar.json',TRIAL/'PROTOCOL.md',DATA/'sessions.json',DATA/'board_2026-12-28.json']
    if (DATA/'board_current_metadata.json').exists():files.append(DATA/'board_current_metadata.json')
    files += [p for p in (DATA/'daily').glob('*.json') if p.stem>BASE_DAY]
    files += list(LEDGER.glob('forecast_*'))+list(RESULT.glob('*.json'))+list(BOARD.glob('*.json'))
    for dirname in ('ledger_opening_v5','ledger_opening_v6'):
        files+=list((OUT/dirname).glob('*.json'))+list((OUT/dirname).glob('*.csv'))
    # Include report checkpoint, latest screen can be reconstructed by score-only.
    p=TRIAL/'progress.json';p.write_text(json.dumps(report(),indent=2));files.append(p)
    unique=sorted(set(files));manifest={str(x.relative_to(ROOT)):sha(x) for x in unique}
    tmp=path.with_suffix('.tmp')
    with zipfile.ZipFile(tmp,'w',zipfile.ZIP_DEFLATED,compresslevel=6) as z:
        for x in unique:z.write(x,str(x.relative_to(ROOT)))
        z.writestr('STATE_MANIFEST.json',json.dumps(manifest,indent=2))
    with zipfile.ZipFile(tmp) as z:assert z.testzip() is None
    os.replace(tmp,path);return str(path)
def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('action',choices=['status','run','checkpoint']);p.add_argument('--calendar-verified',action='store_true');p.add_argument('--checkpoint-path');a=p.parse_args()
    check_freeze()
    if a.action=='run':
        assert a.calendar_verified,'Refresh official calendar verification first'
        r=run()
    elif a.action=='status':r=report()
    else:
        assert a.checkpoint_path;r={'saved':save_checkpoint(Path(a.checkpoint_path))}
    print(json.dumps(r,indent=2))
if __name__=='__main__':main()
