"""V6 opening scoring from supplied, verified snapshots; no execution."""
from datetime import datetime,time,timedelta
from pathlib import Path
from zoneinfo import ZoneInfo
import argparse,json,hashlib
import pandas as pd,numpy as np
from joblib import load
from model import DATA,OUT,COLS,REG,boardmap
from intraday_v5 import CHECKPOINTS,MINUTES,read_bars,window_vol,make_features,sigmoid,logit
from model_v6 import enrich,elig,predict_r,pred_econ,v5_pred
Z=ZoneInfo('Asia/Makassar')
def check_snapshot(meta,day,asof,k,source_status):
    if source_status!='live_operator_verified':return 'WAIT_FEED_NOT_LIVE_VERIFIED'
    if asof.date().isoformat()!=day:return 'WAIT_WRONG_DATE'
    t=asof.hour*60+asof.minute+asof.second/60
    if not k<=t<k+5:return 'WAIT_WRONG_CHECKPOINT'
    if not meta.get('regularMarketTime'):return 'WAIT_NO_QUOTE_TIMESTAMP'
    stamp=datetime.fromtimestamp(meta['regularMarketTime'],Z)
    age=(asof-stamp).total_seconds()
    if stamp.date()!=asof.date() or not 0<=age<=300 or stamp.hour*60+stamp.minute<k:return 'WAIT_STALE_QUOTE'
    if meta.get('exchangeDataDelayedBy') not in (None,0):return 'WAIT_SOURCE_DELAYED'
    return 'OK'
def prior_for(day):
    f=OUT/'ledger_v4'/f'forecast_{day}.csv';m=json.loads(f.with_suffix('.json').read_text())
    assert hashlib.sha256(f.read_bytes()).hexdigest()==m['sha256'],'Frozen daily prior changed'
    assert datetime.fromisoformat(m['created_at_wita']).astimezone(Z).date().isoformat()<=day and m['as_of']<day
    p=pd.read_csv(f).set_index('ticker');return p,m
def score(paths,day,asof,k,source,source_status):
    prior,m=prior_for(day)
    prevfile=DATA/'daily'/f"{m['as_of']}.json";prev=pd.DataFrame(json.loads(prevfile.read_text()),columns=COLS).set_index('ticker')
    v5=load(OUT/'intraday_v5.joblib');model=load(OUT/'v6_models.joblib')['models'][k];boards=boardmap('board_2026-12-28.json')
    rows=[];seen=set()
    for f in paths:
        result={'file':f.name,'day':day,'checkpoint_wita':MINUTES[k],'requested_at_wita':asof.isoformat(),'source':source,'source_status':source_status,'status':'WAIT_INVALID_FILE'}
        try:
            meta,ds=read_bars(json.loads(f.read_text()));ticker=meta['symbol'].split('.')[0];result['ticker']=ticker
            if ticker in seen:result['status']='WAIT_DUPLICATE_TICKER';rows.append(result);continue
            seen.add(ticker)
            if meta.get('regularMarketTime'):result['quote_time_wita']=datetime.fromtimestamp(meta['regularMarketTime'],Z).isoformat()
            result['last_quote']=meta.get('regularMarketPrice')
            result['status']=check_snapshot(meta,day,asof,k,source_status)
            if result['status']!='OK':rows.append(result);continue
            if ticker not in prior.index or ticker not in prev.index or boards.get(ticker) not in REG:
                result['status']='WAIT_UNVALIDATED_BOARD_OR_NO_PRIOR';rows.append(result);continue
            p=prior.loc[ticker];r=ds.get(day,{})
            if not str(p.status).startswith('SCORED') or pd.isna(p.v4_ara_p) or pd.isna(p.v3_ara_p):
                result['status']='WAIT_UNSCORED_DAILY';rows.append(result);continue
            ref=meta.get('regularMarketPreviousClose',meta.get('previousClose'))
            if ref is None or float(ref)!=p.close:
                result['status']='WAIT_REFERENCE_UNVERIFIED';rows.append(result);continue
            # Deduplicate overlapping dates from archived and new snapshots; no future data in history.
            hist={}
            for old in (DATA/'bars').glob(f'*_{ticker}_5m.json'):
                _,dd=read_bars(json.loads(old.read_text()))
                for d,rr in dd.items():
                    if d<day and window_vol(rr,k):hist[d]=window_vol(rr,k)
            for d,rr in ds.items():
                if d<day and window_vol(rr,k):hist[d]=window_vol(rr,k)
            h=[hist[d] for d in sorted(hist)]
            pr=prev.loc[ticker]
            x=make_features(r,k,float(ref),float(p.cap_next),float(p.v3_ara_p),float(p.v4_ara_p),pr.close/pr.previous-1,np.log1p(pr.value),h)
            if x is None:
                result['status']='WAIT_MISSING_CANDLE_OR_ALREADY_ARA';rows.append(result);continue
            a=enrich(pd.DataFrame([{**x,'tier':p.tier}]))
            v5p=float(v5_pred(v5,k,a)[0]);rp=float(predict_r(model['ranker'],a)[0])
            q=rp if model['ara_choice']=='rank_p' else v5p
            result.update(v5_ara_pct=100*v5p,v6_ranker_ara_pct=100*rp,ara_selected_model=model['ara_choice'],economic_cal_gate_pass=model['gate_pass_cal'],execution_enabled=False,economic_model_status='WAIT_OUTSIDE_TRAINING_GATE')
            if bool(elig(a).iloc[0]):
                e=pred_econ(model['economic'],a);ev=float(e[model['economic_choice']][0])
                result.update(modeled_fill_pct=100*float(e['p_fill_model'][0]),modeled_positive_given_fill_pct=100*float(e['p_positive_given_fill'][0]),modeled_positive_attempt_pct=100*float(e['p_positive_attempt'][0]),modeled_net_ev_per_attempt_pct=100*ev,economic_model_status='PAPER_RESEARCH_ONLY')
            result.update(tier=p.tier,reference=x['reference'],opening_high=x['opening_high'],opening_low=x['opening_low'],signal_price=x['signal_price'],cap=x['cap'],prior_ara_pct=100*x['prior_p'],ara_after_checkpoint_pct=100*q,remaining_to_cap_pct=100*x['distance_cap'],rvol=x['rvol'],vwap_proxy_distance_pct=x['vwap_dist']*100,volume_available=True,candle_complete=True,order_book_available=False,status='WATCH_RESEARCH_ONLY')
            if not bool(elig(a).iloc[0]):
                result['status']='WATCH_LIQUIDITY_OR_HEADROOM_RISK'
        except Exception as e:result['status']='WAIT_INVALID_FILE';result['diagnostic']=str(e)
        rows.append(result)
    return pd.DataFrame(rows)
def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--snapshots',required=True);p.add_argument('--day',required=True);p.add_argument('--asof',required=True);p.add_argument('--checkpoint',type=int,choices=CHECKPOINTS,required=True);p.add_argument('--source',required=True);p.add_argument('--feed-status',choices=['live_operator_verified','delayed','unknown'],required=True);p.add_argument('--output',required=True);p.add_argument('--archive',action='store_true',help='Freeze actual scored snapshot for prospective research');a=p.parse_args()
    now=datetime.now(Z);asof=datetime.fromisoformat(a.asof);assert asof.tzinfo is not None
    asof=asof.astimezone(Z)
    if abs((now-asof).total_seconds())>300:raise ValueError('asof must reflect current run, not replay')
    q=score(sorted(Path(a.snapshots).glob('*.json')),a.day,asof,a.checkpoint,a.source,a.feed_status)
    q.to_csv(a.output,index=False)
    if a.archive:
        from ledger_opening_v6 import freeze
        if len(q) and q.status.str.startswith('WATCH_').any():
            print(freeze(q,a.day,a.checkpoint,asof,a.source))
        else:print('No eligible fresh snapshot; no scored forecast archived')
    print(q.status.value_counts().to_dict() if len(q) else {'WAIT_NO_SNAPSHOT':True})
if __name__=='__main__':main()
