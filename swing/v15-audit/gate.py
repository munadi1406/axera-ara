import pandas as pd
stats=pd.read_csv('valid.csv',index_col=0)
t=stats.loc['total']
a=pd.read_csv('coverage.csv')
z=pd.read_csv('third.csv')
tests={
'sample':len(a)==100 and a.code.nunique()==100 and sum(a.liquid)>=70 and sum(a.removed)>=10,
'coverage':t.coverage>=.995,
'per_ticker':a.coverage.dropna().ge(.98).all(),
'open_pairs':t.openN>=1000 and t.openCodes>=30 and all(stats.loc[f'year_{y}','openN']>0 for y in range(2023,2027)),
'open':t.o_match>=.98,'high':t.h_match>=.99,'low':t.l_match>=.99,'close':t.c_match>=.995,
'over_2_ticks':t.all_rate2<=.001,
'price_consistency':t.bad+t.badIDX==0,
'copy_gap':abs(t.copyYahoo-t.copyIDX)<=.03,
'false_copy':t.falseRate<=.01,
'third_source':None if len(z.dropna())<200 else ((z.third_open-z.yo).abs()<=z.tick).mean()>=.98,
'corporate_actions_verified':None,'historical_boards_verified':None}
with open('gate.csv','w') as f:
 print('metric,status',file=f)
 for k,v in tests.items():print(k,'UNVERIFIED' if v is None else 'PASS' if v else 'FAIL',sep=',',file=f)
if not all(tests.values()): raise SystemExit('BLOCKED: no strategy evaluation')
