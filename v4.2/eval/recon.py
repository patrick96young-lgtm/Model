import json,datetime,sys
import os
ms=json.load(open(os.environ.get('MONITOR_STATE_JSON','data/monitor-state.json')))
def clip(x,a=-2,b=2): return max(a,min(b,x))
def trend(hist,now,minutes):
    pts=[p for p in hist if now-p['t']<=minutes*60000]
    if len(pts)<20: return None
    xs=[(p['t']-pts[0]['t'])/3600000 for p in pts]; ys=[p['price'] for p in pts]
    n=len(xs); mx=sum(xs)/n; my=sum(ys)/n
    den=sum((x-mx)**2 for x in xs)
    if not den: return None
    slope=sum((x-mx)*(ys[i]-my) for i,x in enumerate(xs))/den
    inter=my-slope*mx
    resid=[y-(inter+slope*xs[i]) for i,y in enumerate(ys)]
    sd=(sum(r*r for r in resid)/n)**.5
    sst=sum((y-my)**2 for y in ys)
    r2=1-sum(r*r for r in resid)/sst if sst else 0
    return dict(slope=slope/my*100,r2=r2,z=resid[-1]/sd if sd else 0)
def ret(hist,idx,minutes):
    now=hist[idx]['t']; target=now-minutes*60000; best=None
    for p in hist[:idx+1]:
        if p['t']<=target: best=p
    if not best or now-best['t']>(minutes+5)*60000: return None
    return (hist[idx]['price']/best['price']-1)*100
def at(s,ts):
    h=ms['history'][s]
    idx=max(i for i,p in enumerate(h) if p['t']<=ts)
    return h,idx
for tstr in sys.argv[1:]:
    ts=datetime.datetime.strptime(tstr,'%Y-%m-%d %H:%M').timestamp()*1000
    print('=====',tstr)
    for s in ['WETH','WBTC','LINK','UNI','AAVE']:
        h,idx=at(s,ts); now=h[idx]['t']; hist=h[:idx+1]
        t1=trend(hist,now,60); t4=trend(hist,now,240)
        tr=clip((t1['slope']*t1['r2']+t4['slope']*t4['r2'])/0.25) if t1 and t4 else None
        r15=ret(hist,idx,15); r60=ret(hist,idx,60)
        mom=clip((r15*2+r60)/0.5) if r15 is not None and r60 is not None else None
        pts24=[p for p in hist if now-p['t']<=24*3600000]
        hi=max(p['price'] for p in pts24); lo=min(p['price'] for p in pts24)
        pos=(hist[-1]['price']-lo)/(hi-lo) if hi>lo else .5
        mr=(-t4['z']+(0.5-pos)*2)/2 if t4 else None
        imp=hist[-1].get('impact')
        print(s, datetime.datetime.fromtimestamp(now/1000).strftime('%H:%M'), 'px',round(hist[-1]['price'],5),'trend',None if tr is None else round(tr,2),'mom',None if mom is None else round(mom,2),'r15',r15,'r60',r60,'mr',None if mr is None else round(mr,2),'z4',round(t4['z'],2) if t4 else None,'pos24',round(pos,2),'liq', None if imp is None else round(clip(-imp),2), 't1',t1 and (round(t1['slope'],3),t1['r2']),'t4',t4 and (round(t4['slope'],3),t4['r2']))
