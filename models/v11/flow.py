"""Offline diagnostics for authorized data only. No inference of aggressor from price."""
import json,sys
from orderbook_v6 import aware,regular
from orderbook_v8 import summarize
def inspect(data):
    wait=dict(status='WAIT_UNVERIFIED',execution_enabled=False,trained=False)
    if not all(data.get(k) is True for k in ['authorized','calendar_verified','complete_window','aggressor_verified']):return wait
    now=aware(data['as_of'])
    trades=data['trades'];books=data['books']
    if len(trades)<2 or len(books)<2 or not regular(now):return wait
    b=summarize(books,now,True)
    if b['status']!='WATCH_DEPTH_RESEARCH_ONLY':return wait
    start,end=[aware(s['exchange_time']) for s in (books[0],books[-1])]
    if any(not regular(aware(s['exchange_time'])) for s in books):return wait
    prev=start;ids=set();buy=sell=0
    for r in trades:
        ts=aware(r['exchange_time'])
        if not (prev<=ts<=end and ts<=aware(r['received_at'])<=now and regular(ts)):return wait
        if not r['id'] or r['id'] in ids or any(r[k]!=b[k] for k in ['source','ticker']):return wait
        ids.add(r['id']);prev=ts
        n=r['shares']
        if type(n)!=int or n<=0 or r['aggressor'] not in ['BUY','SELL']:return wait
        if r['aggressor']=='BUY':buy+=n
        else:sell+=n
    return dict(status='RESEARCH_ONLY',execution_enabled=False,trained=False,buy_shares=buy,sell_shares=sell,trade_imbalance=(buy-sell)/(buy+sell),book=b)
if __name__=='__main__':
    try:print(json.dumps(inspect(json.load(open(sys.argv[1]))),indent=2))
    except (ValueError,TypeError,KeyError,IndexError,OverflowError):print('WAIT_INVALID_INPUT')
