import json,datetime,sys
M={'WETH':'ETH','WBTC':'BTC','LINK':'LINK','UNI':'UNI','AAVE':'AAVE','PEPE':'PEPE','SHIB':'SHIB','COMP':'COMP','LDO':'LDO','CRV':'CRV','ENS':'ENS'}
def clip(x,a=-2,b=2): return max(a,min(b,x))
def load(p,g):
    d=json.load(open(f'cb{g}_{M[p]}.json'))
    return sorted([dict(t=c[0]*1000,low=c[1],high=c[2],open=c[3],close=c[4],vol=c[5]) for c in d],key=lambda x:x['t'])
def trend(pts):
    if len(pts)<4: return None
    xs=[(p['t']-pts[0]['t'])/3600000 for p in pts]; ys=[p['price'] for p in pts]
    n=len(xs); mx=sum(xs)/n; my=sum(ys)/n
    den=sum((x-mx)**2 for x in xs)
    slope=sum((x-mx)*(ys[i]-my) for i,x in enumerate(xs))/den
    inter=my-slope*mx
    resid=[y-(inter+slope*xs[i]) for i,y in enumerate(ys)]
    sd=(sum(r*r for r in resid)/n)**.5
    sst=sum((y-my)**2 for y in ys)
    r2=1-sum(r*r for r in resid)/sst if sst else 0
    return dict(slope=slope/my*100,r2=r2,z=resid[-1]/sd if sd else 0)
def price_at(c5,ts):
    # last candle whose end <= ts, else last start<=ts
    best=None
    for c in c5:
        if c['t']+300000<=ts: best=c
    return best
def compute(sym,ts):
    c5=load(sym,'5m'); c1=load(sym,'1h')
    hist=[dict(t=c['t']+300000,price=c['close']) for c in c5 if c['t']+300000<=ts]
    now=ts
    p_now=hist[-1]['price']
    def win(m): return [p for p in hist if now-p['t']<=m*60000]
    t1=trend(win(60)); t4=trend(win(240))
    tr=clip((t1['slope']*t1['r2']+t4['slope']*t4['r2'])/0.25)
    def ret(m):
        b=[p for p in hist if p['t']<=now-m*60000]
        return (p_now/b[-1]['price']-1)*100 if b else None
    r15=ret(15); r60=ret(60)
    mom=clip((r15*2+r60)/0.5)
    w24=win(24*60); hi=max(p['price'] for p in w24); lo=min(p['price'] for p in w24)
    pos=(p_now-lo)/(hi-lo) if hi>lo else .5
    mr=clip((-t4['z']+(0.5-pos)*2)/2)
    # hourly alternative for 1h/4h trend
    hc=[c for c in c1 if c['t']+3600000<=ts]
    return dict(px=p_now,trend=round(tr,2),mom=round(mom,2),r15=round(r15,3),r60=round(r60,3),mr=round(mr,2),z4=round(t4['z'],2),pos24=round(pos,2),t1=(round(t1['slope'],3),round(t1['r2'],2)),t4=(round(t4['slope'],3),round(t4['r2'],2)))
tstr=sys.argv[1]
ts=datetime.datetime.strptime(tstr,'%Y-%m-%d %H:%M').timestamp()*1000
for s in sys.argv[2:] or M:
    print(s,compute(s,ts))
