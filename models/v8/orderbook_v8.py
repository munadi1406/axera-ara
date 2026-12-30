"""Research-only authorized snapshot sequence. No order book data is synthesized."""
from datetime import datetime
import json,argparse
from pathlib import Path
from orderbook_v6 import feature,aware,archive,Z
def summarize(snapshots,now,calendar_verified=False):
    if len(snapshots)<2:return {'status':'WAIT_NEED_MULTIPLE_SNAPSHOTS','model_trained':False}
    q=[]
    for s in snapshots:
        f=feature(s,now,calendar_verified)
        if f['status']!='WATCH_DEPTH_RESEARCH_ONLY':return dict(f,model_trained=False)
        if min(len(s['bids']),len(s['asks']))<5:return {'status':'WAIT_INSUFFICIENT_5_LEVELS','model_trained':False}
        q.append((s,f))
    t=[aware(s['exchange_time']) for s,f in q]
    if not all(a<b for a,b in zip(t,t[1:])):return {'status':'WAIT_DUPLICATE_OR_NONMONOTONIC','model_trained':False}
    if len({s['ticker'] for s,f in q})!=1 or len({s['source'] for s,f in q})!=1:return {'status':'WAIT_MIXED_FEED','model_trained':False}
    def units(s,side):return {float(p):float(q)*(100 if s['quantity_unit']=='lots' else 1) for p,q in s[side][:5]}
    a,fa=q[0];b,fb=q[-1];bid0,bid1=units(a,'bids'),units(b,'bids');ask0,ask1=units(a,'asks'),units(b,'asks')
    return {'status':'WATCH_DEPTH_RESEARCH_ONLY','ticker':b['ticker'],'source':b['source'],'snapshot_count':len(q),'span_seconds':(t[-1]-t[0]).total_seconds(),'exchange_time_wita':t[-1].isoformat(),'spread_bps':fb['spread_bps'],'imbalance_5':fb['imbalance_5'],'imbalance_change_5':fb['imbalance_5']-fa['imbalance_5'],'spread_change_bps':fb['spread_bps']-fa['spread_bps'],'microprice':fb['microprice'],'bid_depth_shares':sum(bid1.values()),'ask_depth_shares':sum(ask1.values()),'bid_depth_change_shares':sum(bid1.values())-sum(bid0.values()),'ask_depth_change_shares':sum(ask1.values())-sum(ask0.values()),'bid_common_price_quantity_change':sum(bid1[p]-bid0[p] for p in bid0.keys()&bid1.keys()),'ask_common_price_quantity_change':sum(ask1[p]-ask0[p] for p in ask0.keys()&ask1.keys()),'model_trained':False,'execution_enabled':False,'note':'Changes in displayed depth do not establish actual fills, cancellation, spoofing intent or ARA probability.'}
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('snapshots');p.add_argument('--calendar-verified',action='store_true');a=p.parse_args()
    print(json.dumps(summarize(json.loads(Path(a.snapshots).read_text()),datetime.now(Z),a.calendar_verified),indent=2))
