"""Independent diagnostic: prior-close tick vs legacy raw-price tick, recent V4 test only."""
import json,pandas as pd
from intraday import load_daily
from model_v8 import regular_cap,NEW,OUT
def main():
    pred=pd.read_csv(OUT/'v4_validation_predictions.csv')
    d=load_daily().reset_index()
    q=pred.merge(d[['ticker','day','previous','high','volume']],left_on=['ticker','target_date'],right_on=['ticker','day'],validate='one_to_one')
    q=q[q.previous.eq(q.close)&q.volume.gt(0)].copy()
    q['v8_cap']=q.close.map(regular_cap);q['legacy_cap']=q.cap_next
    q['changed']=q.v8_cap.ne(q.legacy_cap);q['legacy_hit']=q.high.eq(q.legacy_cap);q['corrected_hit']=q.high.eq(q.v8_cap)
    q['legacy_valid']=q.high.le(q.legacy_cap);q['corrected_valid']=q.high.le(q.v8_cap)
    r=dict(rows=len(q),cap_changed=int(q.changed.sum()),legacy_hits=int(q.legacy_hit.sum()),corrected_hits=int(q.corrected_hit.sum()),legacy_invalid=int((~q.legacy_valid).sum()),corrected_invalid=int((~q.corrected_valid).sum()),new_hits=int((q.corrected_hit&~q.legacy_hit).sum()),removed_hits=int((q.legacy_hit&~q.corrected_hit).sum()),note='Two cap hypotheses; neither confirmed intraday cap feed. Different historical hit totals do NOT establish which hypothesis is right. V8 marks any high at/above lower disagreeing cap ambiguous; conservative entry limit uses lower estimate. Frozen V4 not modified.')
    (NEW/'cap_audit.json').write_text(json.dumps(r,indent=2));q[q.changed][['ticker','day','close','high','legacy_cap','v8_cap','legacy_hit','corrected_hit','legacy_valid','corrected_valid']].to_csv(NEW/'cap_audit_changed.csv',index=False)
    print(r)
if __name__=='__main__':main()
