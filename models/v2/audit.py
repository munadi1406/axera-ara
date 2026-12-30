import csv,json,collections,random,statistics
def quant(a,p):return sorted(a)[round(p*(len(a)-1))]
def bydate(file,key):
    d=collections.defaultdict(list)
    for r in csv.DictReader(open(file)):d[r[key]].append(r)
    return [d[k] for k in sorted(d)]
def paired():
    days=bydate('oos.csv','next_date')
    out={}
    for n in [1,3,5,10,20]:
        rng=random.Random(2026)
        def hits(d,k):
            return sum(int(float(x['ara'])) for x in sorted(d,key=lambda a:-float(a[k]))[:n])
        diff=[hits(d,'ara_p')-hits(d,'v1') for d in days]
        assert len(diff)==60
        blocks=[sum(diff[i:i+5]) for i in range(0,60,5)]
        sums=[sum(rng.choices(blocks,k=12)) for _ in range(5000)]
        out[n]=dict(net_extra_hits=sum(diff),days_better=sum(v>0 for v in diff),days_worse=sum(v<0 for v in diff),interval_95=[quant(sums,.025),quant(sums,.975)])
    json.dump(out,open('paired.json','w'),indent=2)
    print(out)
if __name__=='__main__':paired()
