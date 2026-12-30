from strategy import *
q=pd.read_csv(R/'trials.csv').query("method=='walk' and cohort=='broad'").copy()
b=pd.read_csv(I/'bars.csv.gz')
d=pd.read_csv(I/'daily.csv.gz')
s=pd.read_csv(R/'signals.csv')
q=q.merge(s[['day','ticker','rule','ref','price']],on=['day','ticker','rule'],validate='1:1')
q['minute']=605+q.k
q=q.merge(b[['day','ticker','minute','open']],on=['day','ticker','minute'],how='left',validate='m:1')
q['tick']=q.ref.map(tick)
q['e']=q.open+q.tick
q['gross_exit']=(1+q.net)*q.e*1.0015/.9975+q.tick
q['gross_same_path']=q.gross_exit/q.open-1
q['no_fee']=(1+q.net)*1.0015/.9975-1
q=q[q.net.notna()&q.outcome.ne('no_fill')]
z=q.groupby('rule')[['gross_same_path','no_fee','net']].mean()
print(z);z.to_csv(R/'costs.csv')
g=pd.read_csv(R/'grid_summary.csv')
print('positive net fill, zero unknown',sum(g.net_fill>0),sum(g.zero_unknown>0))
print(g.sort_values('net_pick').tail(3)[['rule','tp','sl','hold','net_pick']])
