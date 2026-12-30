"""Safely ingest completed official IDX daily summaries. No order access."""
from pathlib import Path
from datetime import datetime, date
from zoneinfo import ZoneInfo
import argparse,json,urllib.request,os
from model import DATA
BASE='https://www.idx.id/primary/'
FIELDS=['StockCode','Previous','OpenPrice','High','Low','Close','Volume','Value','Frequency','ForeignSell','ForeignBuy','Remarks']
def get(url):
    req=urllib.request.Request(url,headers={'User-Agent':'Mozilla/5.0','Accept':'application/json'})
    with urllib.request.urlopen(req,timeout=30) as r:return json.load(r)
def atomic(path,obj):
    tmp=path.with_suffix('.tmp');tmp.write_text(json.dumps(obj,separators=(',',':')),encoding='utf-8');os.replace(tmp,path)
def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--date',action='append',required=True,help='Every missing completed trading date YYYY-MM-DD; verify official holiday calendar')
    a=p.parse_args();now=datetime.now(ZoneInfo('Asia/Makassar'))
    existing=json.loads((DATA/'sessions.json').read_text())
    items={}
    for day in sorted(set(a.date)):
        d=date.fromisoformat(day)
        if d>now.date() or (d==now.date() and now.hour<17):raise ValueError('Only completed sessions after 17.00 WITA')
        if day in existing:raise ValueError('Existing session; refusing silent replacement')
        x=get(BASE+'TradingSummary/GetStockSummary?date='+d.strftime('%Y%m%d')+'&start=0&length=2000')
        rows=x['data'];assert len(rows)==x['recordsTotal'] and len(rows)>=500 and all(z['Date'].startswith(day) for z in rows)
        assert len({z['StockCode'] for z in rows})==len(rows)
        items[day]=[[z.get(k) for k in FIELDS] for z in rows]
    b=get(BASE+'ListedCompany/GetCompanyProfiles?start=0&length=2000')
    assert len(b['data'])==b['recordsTotal'] and len(b['data'])>=500
    profile={'data':[{'Code':z['KodeEmiten'],'Name':z['NamaEmiten'],'ListingBoard':z['PapanPencatatan'],'ListingDate':z['TanggalPencatatan'],'Sector':z['Sektor']} for z in b['data']]}
    for day,rows in items.items():atomic(DATA/'daily'/f'{day}.json',rows)
    atomic(DATA/'sessions.json',sorted(existing+list(items)))
    atomic(DATA/'board_2026-12-28.json',profile)
    atomic(DATA/'board_current_metadata.json',{'fetched_at':now.isoformat(),'source':'IDX ListedCompany/GetCompanyProfiles','historical_board_unverified':True})
    print('Verified and ingested',list(items));print('Check calendar for any missing sessions, then model.py --score-only')
if __name__=='__main__':main()
