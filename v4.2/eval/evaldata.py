import json,datetime,math,re,statistics as st
import os
W=['趨勢線','動量','均值回歸','情緒新聞','大戶','流動性','交易量','技術','KOL']
rows=[]
for line in open(os.environ.get('TOKEN_ANALYSIS_MD','data/token-analysis.md')):
    if '趨勢線' in line and 'KOL' in line and 'USDC' not in line:
        p=[x.strip() for x in line[2:].split('|')]
        ax={}
        for k in W:
            m=re.search(k+r' ([+-]?[\d.]+|無)',p[5]); ax[k]=None if m.group(1)=='無' else float(m.group(1))
        rows.append(dict(t=p[0],sym=p[1],px=float(p[2].replace('價格 $','')),comp=float(p[3].replace('複合分 ','')),ax=ax))
tss=sorted(set(r['t'] for r in rows))
print('v4.2 timestamps',len(tss),tss)
M={'WETH':'ETH','WBTC':'BTC','LINK':'LINK','UNI':'UNI','AAVE':'AAVE','PEPE':'PEPE','SHIB':'SHIB','COMP':'COMP','LDO':'LDO','CRV':'CRV','ENS':'ENS'}
def load(p):
    d=json.load(open(f'cb5m_{M[p]}.json'))
    return sorted([(c[0]*1000+300000,c[4]) for c in d])
CB={s:load(s) for s in M}
def cb_at(s,ts):
    best=None
    for t,c in CB[s]:
        if t<=ts: best=(t,c)
    return best
def ms(t): return datetime.datetime.strptime(t,'%Y-%m-%d %H:%M').timestamp()*1000
idx={(r['t'],r['sym']):r for r in rows}
samples=[]
for i,t in enumerate(tss[:-1]):
    tn=tss[i+1]
    for s in M:
        a=idx.get((t,s)); b=idx.get((tn,s))
        if not a or not b: continue
        fwd_rec=math.log(b['px']/a['px'])*100
        ca=cb_at(s,ms(t)); cbn=cb_at(s,ms(tn))
        fwd_cb=math.log(cbn[1]/ca[1])*100 if ca and cbn else None
        # staleness of cb
        samples.append(dict(t=t,tn=tn,sym=s,comp=a['comp'],ax=a['ax'],fwd_rec=fwd_rec,fwd_cb=fwd_cb,gap_h=(ms(tn)-ms(t))/3600000, cb_age_min=(ms(t)-ca[0])/60000 if ca else None))
json.dump(samples,open('samples.json','w'),ensure_ascii=False)
print('samples',len(samples))
# zero forward counts
for s in M:
    ss=[x for x in samples if x['sym']==s]
    print(s,len(ss),'rec fwd==0:',sum(abs(x['fwd_rec'])<1e-9 for x in ss),'cb fwd==0:',sum(x['fwd_cb'] is not None and abs(x['fwd_cb'])<1e-9 for x in ss), 'cb age max', max((x['cb_age_min'] or 0) for x in ss))
