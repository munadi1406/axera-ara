import csv
rows=list(csv.DictReader(open('today.csv')))
for col in ['ara_p','up5_p','up10_p']:
    for j,r in enumerate(sorted(rows,key=lambda x:-float(x[col])),1):r[col+'_rank']=j
with open('../Axera-V2-2026-12-22.csv','w',encoding='utf-8-sig',newline='') as f:
 w=csv.writer(f)
 w.writerow(['Kode','Penutupan 21 Des','Batas ARA indikatif','Rank ARA','Peluang ARA (%)','Rank +5','Peluang +5 (%)','Rank +10','Peluang +10 (%)','Hit ARA per 100 analog','Return lalu (%)','Volume relatif 20 sesi (kali)','Nilai transaksi (Rp)'])
 for r in rows:
    vals=[v for k in ['ara_p','up5_p','up10_p'] for v in [r[k+'_rank'],round(float(r[k])*100,2)]]
    w.writerow([r['ticker'],int(float(r['close'])),int(float(r['cap'])),*vals,round(float(r['similar_ara_rate'])*100),round(float(r['ret1'])*100,2),round(float(r['volume_rel20']),2),int(float(r['value']))])
