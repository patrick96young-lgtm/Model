import json,datetime,math
exec(open('fit.py').read().split('import sys')[0])
exec(open('score.py').read().split('# verify')[0])
now=datetime.datetime.now(); ts=now.timestamp()*1000
vol=json.load(open('volume.json'))['volume']; ta=json.load(open('ta.json'))['ta']
mon=json.load(open('monitor_live.json'))['snapshot']
whale=json.load(open('whale.json'))['snapshot']['score']
poly=json.load(open('poly.json'))['snapshot']
fg_rev=0.80; news=-1.05
def sent(sym):
    if sym=='CRV': return -0.90
    pm = poly['monthly'].get(sym,{}).get('score') if sym in ('WETH','WBTC') else None
    if pm is None: return round((0.5*news+0.2*fg_rev)/0.7,2)
    return round(0.5*news+0.2*fg_rev+0.3*pm,2)
res={}
for sym in M:
    c5=[c for c in load(sym,'5m') if c['t']+300000<=ts]
    px5=c5[-1]['close']
    w=[c for c in c5 if c['t']+300000>ts-4*3600000]
    s,r2,z=reg([(c['t']-w[0]['t'])/3600000 for c in w],[math.log(c['close']) for c in w])
    f=feats(sym,ts)
    b=[c for c in c5 if c['t']+300000<=ts-120*60000]
    r120=(px5/b[-1]['close']-1)*100
    core = sym in ('WETH','WBTC','LINK','UNI','AAVE')
    ax={}
    ax['趨勢線']= round(clip(2*s*100*r2),2) if core else None
    ax['動量']= round(clip(0.75*r120),2)
    ax['均值回歸']= round(clip(-f['ema50dev']/5),2)
    ax['情緒新聞']= sent(sym)
    ax['大戶']= whale
    if core:
        imp=mon[sym]['impact100Pct']
        ax['流動性']= None if imp is None else round(clip(-imp),2)
    else: ax['流動性']=None
    vs=vol[sym]['score']
    ax['交易量']= None if vs is None else round(vs,2)
    ax['技術']= ta[sym]['score']
    ax['KOL']=0.20
    c=comp(ax)
    res[sym]=dict(ax=ax,comp=round(c+1e-12,2),r120=round(r120,3),slope4h=round(s*100,3),r2=round(r2,3),ema=round(f['ema50dev'],2))
    print(sym, json.dumps(res[sym],ensure_ascii=False))
json.dump(res,open('final_scores.json','w'),ensure_ascii=False,indent=1)
