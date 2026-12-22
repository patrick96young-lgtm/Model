import json,math
S=json.load(open('samples.json'))
core=['WETH','WBTC','LINK','UNI','AAVE']
def pear(a,b):
    n=len(a)
    if n<3: return None
    ma=sum(a)/n; mb=sum(b)/n
    va=sum((x-ma)**2 for x in a); vb=sum((y-mb)**2 for y in b)
    if va==0 or vb==0: return None
    return sum((x-ma)*(y-mb) for x,y in zip(a,b))/(va*vb)**.5
def spear(a,b):
    def rk(v):
        o=sorted(range(len(v)),key=lambda i:v[i]); r=[0]*len(v); i=0
        while i<len(o):
            j=i
            while j+1<len(o) and v[o[j+1]]==v[o[i]]: j+=1
            for k in range(i,j+1): r[o[k]]=(i+j)/2
            i=j+1
        return r
    return pear(rk(a),rk(b))
def hit(pairs):
    ev=[(s,f) for s,f in pairs if s!=0 and abs(f)>1e-9]
    h=sum((s>0)==(f>0) for s,f in ev)
    return h,len(ev)
out={}
for basis in ['fwd_rec','fwd_cb']:
  print('===== basis',basis)
  cs=[x for x in S if x['sym'] in core and x[basis] is not None]
  h,n=hit([(x['comp'],x[basis]) for x in cs])
  print('composite core overall hit',h,'/',n, round(h/n*100,1) if n else None,'pearson',round(pear([x['comp'] for x in cs],[x[basis] for x in cs]),3),'spearman',round(spear([x['comp'] for x in cs],[x[basis] for x in cs]),3))
  for s in core:
    ss=[x for x in cs if x['sym']==s]
    h,n=hit([(x['comp'],x[basis]) for x in ss])
    print('  ',s,h,'/',n, 'pearson', None if pear([x['comp'] for x in ss],[x[basis] for x in ss]) is None else round(pear([x['comp'] for x in ss],[x[basis] for x in ss]),3), 'mean fwd',round(sum(x[basis] for x in ss)/len(ss),3), 'share fwd<0', round(sum(x[basis]<0 for x in ss)/len(ss),2), 'share comp<0', round(sum(x['comp']<0 for x in ss)/len(ss),2))
  allx=[x for x in S if x[basis] is not None]
  h,n=hit([(x['comp'],x[basis]) for x in allx]); print('composite all tokens hit',h,'/',n)
  # baseline: always predict down
  print('  baseline always-down hit core:', sum(x[basis]<0 for x in cs),'/',sum(abs(x[basis])>1e-9 for x in cs))
  print('  baseline always-up hit core:', sum(x[basis]>0 for x in cs),'/',sum(abs(x[basis])>1e-9 for x in cs))
  for ax in ['趨勢線','動量','均值回歸','情緒新聞','大戶','流動性','交易量','技術','KOL']:
    ss=[x for x in cs if x['ax'][ax] is not None]
    h,n=hit([(x['ax'][ax],x[basis]) for x in ss])
    a=[x['ax'][ax] for x in ss]; b=[x[basis] for x in ss]
    # demeaned within token? 
    pc=pear(a,b); sc=spear(a,b)
    vals=sorted(set(a))
    print(f'  {ax}: n={len(ss)} hit {h}/{n} ({(h/n*100 if n else 0):.1f}%) pearson {None if pc is None else round(pc,3)} spearman {None if sc is None else round(sc,3)} distinct {len(vals)} sd {(__import__("statistics").pstdev(a)):.2f}')
