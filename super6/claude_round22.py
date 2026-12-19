import math, itertools
from functools import lru_cache
MAXG=9
def pois(l): return [math.exp(-l)*l**k/math.factorial(k) for k in range(MAXG+1)]
def dist(lh,la,rho=-0.06):
    ph,pa=pois(lh),pois(la); d={}
    for h in range(MAXG+1):
        for a in range(MAXG+1):
            t=1.0
            if h==0 and a==0: t=1-lh*la*rho
            elif h==0 and a==1: t=1+lh*rho
            elif h==1 and a==0: t=1+la*rho
            elif h==1 and a==1: t=1-rho
            d[(h,a)]=ph[h]*pa[a]*t
    s=sum(d.values()); return {k:v/s for k,v in d.items()}
def res(d):
    H=sum(v for (h,a),v in d.items() if h>a); D=sum(v for (h,a),v in d.items() if h==a); return H,D,1-H-D
def fit(odds,total):
    inv=[1/o for o in odds]; s=sum(inv); tgt=[x/s for x in inv]
    best=None
    for i in range(1,200):
        sup=-2.5+i*0.025
        lh=(total+sup)/2; la=(total-sup)/2
        if la<=0.05 or lh<=0.05: continue
        H,D,A=res(dist(lh,la))
        e=(H-tgt[0])**2+(A-tgt[2])**2
        if best is None or e<best[0]: best=(e,lh,la)
    return best[1],best[2],tgt
fx=[("Barcelona","Man City",(1.78,4.2,3.9),3.3),
    ("Aston Villa","PSG",(3.75,3.9,1.88),3.0),
    ("Man Utd","RB Leipzig",(2.04,4.2,3.35),3.5),
    ("Arsenal","Real Madrid",(2.20,3.9,2.92),3.1),
    ("Liverpool","Porto",(1.50,4.6,6.0),3.2),
    ("Dortmund","Inter",(2.50,3.6,2.60),3.0)]
def out(s): return (s[0]>s[1])-(s[0]<s[1])
rows=[]
for h,a,o,t in fx:
    lh,la,tgt=fit(o,t); d=dist(lh,la); H,D,A=res(d)
    R={1:H,0:D,-1:A}
    cands=sorted(d,key=lambda k:-d[k])[:8]
    info=[(c,d[c],R[out(c)]) for c in cands]
    print(f"{h} v {a}: rates {lh:.2f}-{la:.2f}  mkt H/D/A {tgt[0]:.2f}/{tgt[1]:.2f}/{tgt[2]:.2f}  model {H:.2f}/{D:.2f}/{A:.2f}")
    for c,pe,pr in sorted(info,key=lambda x:-(3*x[1]+2*x[2]))[:5]:
        print(f"   {c[0]}-{c[1]}  exact {pe:.3f}  result {pr:.2f}  EP {3*pe+2*pr:.2f}")
    rows.append(info)
def pdist(pe,pr): return {5:pe,2:pr-pe,0:1-pr}
def p13(combo):
    tot={0:1.0}
    for c,pe,pr in combo:
        n={}
        for k,v in tot.items():
            for pts,p in pdist(pe,pr).items(): n[k+pts]=n.get(k+pts,0)+v*p
        tot=n
    return sum(v for k,v in tot.items() if k>=13), sum(k*v for k,v in tot.items())
best13=max(itertools.product(*rows),key=lambda c:p13(c)[0])
bestEP=max(itertools.product(*rows),key=lambda c:p13(c)[1])
for name,c in (("MAX 13+",best13),("MAX EP",bestEP)):
    p,e=p13(c); print(name, [f"{x[0][0]}-{x[0][1]}" for x in c], f"P13+={p:.3f} EP={e:.2f}")
# comparison: draw-heavy alternative
def find(i,s): return [x for x in rows[i] if x[0]==s][0]
for name,picks in (("Alt: Dortmund 1-1",[(2,1),(1,2),(2,1),(2,1),(2,1),(1,1)]),("Alt: Arsenal 1-1 + BVB 1-1",[(2,1),(1,2),(2,1),(1,1),(2,1),(1,1)]),("Alt: Liverpool 2-0",[(2,1),(1,2),(2,1),(2,1),(2,0),(2,1)])):
    c=[find(i,p) for i,p in enumerate(picks)]; p,e=p13(c); print(name,f"P13+={p:.3f} EP={e:.2f}")
import json, datetime
picks=[(2,1),(1,2),(2,1),(2,1),(2,1),(2,1)]
ids=list(range(331,337))
fixtures=[]
for i,(h,a,o,t) in enumerate(fx):
    lh,la,tgt=fit(o,t); d=dist(lh,la)
    fixtures.append({"home":h,"away":a,"decimal_1x2":list(o),"assumed_total_goals":t,
      "market_probabilities":tgt,"goal_rates":[round(lh,3),round(la,3)],"pick":list(picks[i]),
      "top_scores":[[list(k),round(d[k],4)] for k in sorted(d,key=lambda k:-d[k])[:5]]})
c=[find(i,p) for i,p in enumerate(picks)]; p,e=p13(c)
rec={"round_id":"Sky 2026-27 Round 22","deadline":"2026-12-08T20:00:00+00:00",
 "frozen_at":datetime.datetime.now(datetime.timezone.utc).isoformat(),
 "status":"frozen_provisional_research","author":"Claude (took over from ChatGPT)",
 "method":"Poisson with Dixon-Coles rho=-0.06, rates fitted to margin-free 1X2 consensus plus an assumed total-goals line; exact convolution of 5/2/0 points over top-8 scores per fixture",
 "recommended":{"expected_points":round(e,3),"probability_13_plus":round(p,4)},
 "golden_goal":{"match_clock_minute":4},
 "fixtures":fixtures,
 "sources":{"sky":{"url":"https://api.s6.sbgservices.com/v2/round/active"},
  "market":"Public odds listings 6-7 Dec 2026 (Smarkets/William Hill/Betfred, bet365 via Flashscore, Tips.gg, Football Faithful, Footballnation 9-book average). Quote times approximate; refresh before deadline."},
 "note":"Team news not independently verified. Total-goals lines are estimates from O/U 2.5 prices where found."}
json.dump(rec,open('/home/claude/super6-ai/data/prospective/research/round22-threshold.json','w'),indent=2)
