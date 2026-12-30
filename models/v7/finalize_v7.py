"""Apply deterministic cap/verification guards; refresh metrics, never refit or tune."""
import json
import pandas as pd
from model_v7 import NEW,OUT,DAILY_TARGETS,monotone,stats,evaluate
def main():
    daily=pd.read_csv(NEW/'daily_test.csv.gz',parse_dates=['target_date']);daily=monotone(daily)
    daily.to_csv(NEW/'daily_test.csv.gz',index=False,compression='gzip')
    dm=json.load(open(NEW/'daily_metrics.json'))
    dm['metrics']={y:evaluate(daily,y) for y in DAILY_TARGETS}
    dm['postprocess']='Monotone probability, close <= high, impossible targets beyond estimated cap set zero; deterministic constraints, no tuning.'
    (NEW/'daily_metrics.json').write_text(json.dumps(dm,indent=2))
    screen=pd.read_csv(NEW/'historical_daily_screen.csv')
    scored=screen.hit5_p.notna();screen.loc[scored]=monotone(screen.loc[scored].copy())
    baseline=pd.read_csv(OUT/'screen_v4_latest.csv')
    # Preserve the full archived coverage, including summary-only tickers with unknown board.
    extra_cols=['ticker','board','date','close','tier','cap_next','status','v4_ara_p','rank_v4','v3_up5_p','v3_up10_p','v3_up15_p']
    base=baseline[extra_cols].rename(columns={'status':'baseline_status'})
    extra=base[~base.ticker.isin(screen.ticker)][['ticker','board','date','close','tier','cap_next']]
    screen=pd.concat([screen,extra],ignore_index=True)
    replacements=['baseline_status','v4_ara_p','rank_v4','v3_up5_p','v3_up10_p','v3_up15_p']
    screen=screen.drop(columns=replacements,errors='ignore').merge(base[['ticker',*replacements]],on='ticker',how='left',validate='one_to_one')
    screen['status']=screen.status.fillna('WAIT_NOT_SCORED')
    screen['execution_enabled']=False
    screen['freshness']='HISTORICAL_ONLY_AS_OF_2026-12-28'
    dm['inventory']={'tickers':len(screen),'scored':int(screen.hit5_p.notna().sum()),'as_of':'2026-12-28','summary_only_unknown_board':int(screen.board.eq('UNKNOWN').sum())}
    (NEW/'daily_metrics.json').write_text(json.dumps(dm,indent=2))
    screen.to_csv(NEW/'historical_daily_screen.csv',index=False)
    im=json.load(open(NEW/'intraday_metrics.json'));intraday=pd.read_csv(NEW/'intraday_test.csv.gz')
    for k,v in im['checkpoints'].items():
        b=intraday[intraday.checkpoint.eq(int(k))]
        v['test']={col:stats(b,col) for col in ['v5_p','momentum','ev','positive_p']}
        v['test_positive_ev']=stats(b,'ev',0.)
        # Failed calibration gate is never promoted by test postprocessing.
        # No automatic promotion even if a future calibration passes.
        assert not v['gate_pass'], 'This archived benchmark expected all gates to fail.'
    im['postprocess']='Unverified exchange/price alignments counted as unknown on selected candidates; -3% sensitivity penalty, not verified pnl.'
    (NEW/'intraday_metrics.json').write_text(json.dumps(im,indent=2))
    rows=[]
    for y,v in dm['metrics'].items():
        for model,m in [('v7',v),('v3',dm['baseline'].get(y))]:
            if m:
                rows.append(dict(module='daily',target=y,model=model,checkpoint_wita='',picks=m['top']['3']['picks'],hits=m['top']['3']['hits'],precision_pct=100*m['top']['3']['precision_conservative'],ap_pct=m['ap']*100,mean_net_fill_pct='',net_pick_pct='',stress_net_pick_pct=''))
    for k,v in im['checkpoints'].items():
        for model,m in v['test'].items():
            rows.append(dict(module='intraday',target='simulated_net_30min',model=model,checkpoint_wita=f'{int(k)//60:02d}:{int(k)%60:02d}',picks=m['picks'],fills=m['filled'],positive_fills=m['positive'],unknown=m['unknown'],no_fill=m['no_fill'],mean_net_fill_pct=100*m['net_fill'] if m['net_fill'] is not None else '',net_pick_pct=100*m['net_pick'] if m['net_pick'] is not None else '',stress_net_pick_pct=100*m['stress_net_pick'] if m['stress_net_pick'] is not None else '',gate_pass=v['gate_pass']))
    pd.DataFrame(rows).to_csv(NEW/'Axera-V7-Backtest.csv',index=False)
if __name__=='__main__':main()
