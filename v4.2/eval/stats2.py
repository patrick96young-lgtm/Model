import json,math,datetime,statistics as stt
exec(open('stats.py').read().split('out={}')[0])
# EMA smoothed series per core token
exec(open('evaldata.py').read().split('tss=')[0])
exec(open('evaldata.py').read().split('idx={}')[0])
series={}
for s in core:
    rs=sorted([x for x in rows if x['sym']==s],key=lambda x:x['t'])
    sm=rs[0]['comp']; d={rs[0]['t']:sm}
    for r in rs[1:]:
        sm=0.5*r['comp']+0.5*sm; d[r['t']]=sm
    series[s]=d
def fwd_h(s,t,h):
    t0=ms(t); a=cb_at(s,t0); b=cb_at(s,t0+h*3600000)
    if not a or not b: return None
    if b[0] < t0+h*3600000-15*60000: return None
    return math.log(b[1]/a[1])*100
for h in [1,2,4]:
    print('=== fixed horizon',h,'h (Coinbase)')
    cs=[]
    for x in S:
        if x['sym'] not in core: continue
        f=fwd_h(x['sym'],x['t'],h)
        if f is None: continue
        cs.append((x,f))
    hh,n=hit([(x['comp'],f) for x,f in cs]); print(' composite raw hit',hh,'/',n, f'{hh/n*100:.1f}%','pearson',round(pear([x["comp"] for x,f in cs],[f for x,f in cs]),3))
    hh,n=hit([(series[x['sym']][x['t']],f) for x,f in cs]); print(' composite EMA hit',hh,'/',n, f'{hh/n*100:.1f}%','pearson',round(pear([series[x["sym"]][x["t"]] for x,f in cs],[f for x,f in cs]),3))
    print(' always-down', sum(f<0 for x,f in cs),'/',len(cs), ' always-up', sum(f>0 for x,f in cs))
    for s in core:
        sub=[(x,f) for x,f in cs if x['sym']==s]; hh,n=hit([(x['comp'],f) for x,f in sub]); print('   ',s,hh,'/',n)
    for ax in W:
        sub=[(x,f) for x,f in cs if x['ax'][ax] is not None]
        hh,n=hit([(x['ax'][ax],f) for x,f in sub]); pc=pear([x['ax'][ax] for x,f in sub],[f for x,f in sub]); sc=spear([x['ax'][ax] for x,f in sub],[f for x,f in sub])
        print(f'   {ax}: hit {hh}/{n} ({hh/n*100:.1f}%) pearson {pc if pc is None else round(pc,3)} spearman {sc if sc is None else round(sc,3)}')
# next-reading basis, include EMA
for basis in ['fwd_rec','fwd_cb']:
    cs=[x for x in S if x['sym'] in core and x[basis] is not None]
    hh,n=hit([(series[x['sym']][x['t']],x[basis]) for x in cs]); print(basis,'EMA composite hit',hh,'/',n, round(hh/n*100,1),'pearson',round(pear([series[x['sym']][x['t']] for x in cs],[x[basis] for x in cs]),3))
# distribution
comps=[x['comp'] for x in rows if x['sym'] in core]
print('core composite n',len(comps),'min',min(comps),'max',max(comps),'mean',round(stt.mean(comps),3),'sd',round(stt.pstdev(comps),3))
import collections
print('share |comp|>=0.3', sum(abs(c)>=0.3 for c in comps)/len(comps), '>=0.4',sum(abs(c)>=0.4 for c in comps)/len(comps),'>=0.6',sum(abs(c)>=0.6 for c in comps)/len(comps),'>=0.8',sum(abs(c)>=0.8 for c in comps)/len(comps))
print('share comp<0', sum(c<0 for c in comps)/len(comps))
sm_all=[v for s in core for v in series[s].values()]
print('EMA min',round(min(sm_all),3),'max',round(max(sm_all),3))
allc=[x['comp'] for x in rows]
print('all tokens composite min',min(allc),'max',max(allc))
# axis contribution variance: weight*score
Wt={'趨勢線':4,'動量':12,'均值回歸':12,'情緒新聞':8,'大戶':16,'流動性':8,'交易量':14,'技術':16,'KOL':10}
for ax in W:
    v=[x['ax'][ax] for x in rows if x['sym'] in core and x['ax'][ax] is not None]
    print(ax,'mean',round(stt.mean(v),3),'sd',round(stt.pstdev(v),3),'weighted sd contrib',round(Wt[ax]/100*stt.pstdev(v),3))
# forward return magnitude
fr=[abs(x['fwd_rec']) for x in S if x['sym'] in core]
print('median |fwd next reading| %', round(stt.median(fr),3), 'mean', round(stt.mean(fr),3))
