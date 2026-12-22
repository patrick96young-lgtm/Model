import json,datetime,math,re
import os
M={'WETH':'ETH','WBTC':'BTC','LINK':'LINK','UNI':'UNI','AAVE':'AAVE','PEPE':'PEPE','SHIB':'SHIB','COMP':'COMP','LDO':'LDO','CRV':'CRV','ENS':'ENS'}
def clip(x,a=-2,b=2): return max(a,min(b,x))
cache={}
def load(p,g):
    if (p,g) not in cache:
        d=json.load(open(f'cb{g}_{M[p]}.json'))
        cache[(p,g)]=sorted([dict(t=c[0]*1000,low=c[1],high=c[2],open=c[3],close=c[4],vol=c[5]) for c in d],key=lambda x:x['t'])
    return cache[(p,g)]
def reg(xs,ys):
    n=len(xs); mx=sum(xs)/n; my=sum(ys)/n
    den=sum((x-mx)**2 for x in xs)
    if not den: return 0,0,0
    slope=sum((x-mx)*(ys[i]-my) for i,x in enumerate(xs))/den
    inter=my-slope*mx
    resid=[y-(inter+slope*xs[i]) for i,y in enumerate(ys)]
    sd=(sum(r*r for r in resid)/n)**.5
    sst=sum((y-my)**2 for y in ys)
    r2=1-sum(r*r for r in resid)/sst if sst else 0
    return slope,r2,(resid[-1]/sd if sd else 0)
rows=[]
for line in open(os.environ.get('TOKEN_ANALYSIS_MD','data/token-analysis.md')):
    if '趨勢線' in line and 'KOL' in line and 'USDC' not in line:
        p=[x.strip() for x in line[2:].split('|')]
        ax={}
        for k in ['趨勢線','動量','均值回歸']:
            m=re.search(k+r' ([+-]?[\d.]+|無)',p[5]); ax[k]=None if m.group(1)=='無' else float(m.group(1))
        rows.append((p[0],p[1],float(p[2].replace('價格 $','')),ax))
def feats(sym,ts):
    c5=[c for c in load(sym,'5m') if c['t']+300000<=ts]
    c1=[c for c in load(sym,'1h') if c['t']+3600000<=ts]
    f={}
    if len(c5)<60 or len(c1)<50: return None
    px=c5[-1]['close']
    # 4h log regression on 5m closes
    w=[c for c in c5 if c['t']+300000>ts-4*3600000]
    s,r2,z=reg([(c['t']-w[0]['t'])/3600000 for c in w],[math.log(c['close']) for c in w])
    f['t4_5m']=s*100*r2; f['z4_5m']=z
    w=[c for c in c1[-4:]]
    s,r2,z=reg([(c['t']-w[0]['t'])/3600000 for c in w],[math.log(c['close']) for c in w])
    f['t4_1h']=s*100*r2
    # returns
    def back(mins):
        b=[c for c in c5 if c['t']+300000<=ts-mins*60000]
        return (px/b[-1]['close']-1)*100 if b else None
    f['r15']=back(15); f['r30']=back(30); f['r60']=back(60); f['r120']=back(120)
    # ema50 hourly
    closes=[c['close'] for c in c1]
    k=2/51; e=closes[0]
    for x in closes[1:]: e=x*k+e*(1-k)
    f['ema50dev']=(px/e-1)*100
    w24=c1[-24:]; hi=max(c['high'] for c in w24); lo=min(c['low'] for c in w24)
    f['pos24']=(px-lo)/(hi-lo) if hi>lo else .5
    w48=c1[-48:]; hi=max(c['high'] for c in w48); lo=min(c['low'] for c in w48)
    f['pos48']=(px-lo)/(hi-lo) if hi>lo else .5
    f['px']=px
    return f
import sys
out=[]
for ts,sym,px,ax in rows:
    t=datetime.datetime.strptime(ts,'%Y-%m-%d %H:%M').timestamp()*1000
    f=feats(sym,t)
    if f: out.append((ts,sym,ax,f))
json.dump(out,open('feats.json','w'))
def corr(a,b):
    n=len(a); ma=sum(a)/n; mb=sum(b)/n
    va=sum((x-ma)**2 for x in a); vb=sum((y-mb)**2 for y in b)
    return sum((x-ma)*(y-mb) for x,y in zip(a,b))/(va*vb)**.5 if va and vb else 0
for axis,keys in [('趨勢線',['t4_5m','t4_1h']),('動量',['r15','r30','r60','r120']),('均值回歸',['ema50dev','z4_5m','pos24','pos48'])]:
    for k in keys:
        pairs=[(o[2][axis],o[3][k]) for o in out if o[2][axis] is not None and o[3][k] is not None]
        a=[p[0] for p in pairs]; b=[p[1] for p in pairs]
        # slope
        mb=sum(b)/len(b); ma=sum(a)/len(a)
        sl=sum((y-mb)*(x-ma) for x,y in zip(a,b))/sum((y-mb)**2 for y in b)
        print(axis,k,len(pairs),'corr',round(corr(a,b),3),'slope axis/feat',round(sl,3))
