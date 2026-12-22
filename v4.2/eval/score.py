import json
import os
W={'趨勢線':4,'動量':12,'均值回歸':12,'情緒新聞':8,'大戶':16,'流動性':8,'交易量':14,'技術':16,'KOL':10}
def comp(ax):
    num=0; den=0
    for k,w in W.items():
        v=ax.get(k)
        if v is None: continue
        num+=w*v; den+=w
    return num/den if den else None
# verify historical
import re
bad=0;n=0
for line in open(os.environ.get('TOKEN_ANALYSIS_MD','data/token-analysis.md')):
    if '趨勢線' in line and 'KOL' in line and 'USDC' not in line:
        p=[x.strip() for x in line[2:].split('|')]
        ax={}
        for k in W:
            m=re.search(k+r' ([+-]?[\d.]+|無)',p[5]); ax[k]=None if m.group(1)=='無' else float(m.group(1))
        c=comp(ax); rec=float(p[3].replace('複合分 ',''))
        n+=1
        if abs(round(c,2)-rec)>0.011: bad+=1; print('mismatch',p[0],p[1],round(c,3),rec)
print('checked',n,'mismatch',bad)
