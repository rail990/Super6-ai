import numpy as np, pandas as pd, sys
from scipy.spatial import cKDTree
from scipy.stats import poisson
G=10
d=pd.read_csv('/home/claude/data_ext/cfmd/data/Matches.csv',low_memory=False)
d=d[d.Division.isin(['E0','E1'])].dropna(subset=['OddHome','OddDraw','OddAway','Over25','Under25','FTHome','FTAway']).copy()
d['MatchDate']=pd.to_datetime(d.MatchDate)
d=d[(d[['OddHome','OddDraw','OddAway','Over25','Under25']]>1.01).all(1)].reset_index(drop=True)
inv=1/d[['OddHome','OddDraw','OddAway']].values; P=inv/inv.sum(1,keepdims=True)
io=1/d[['Over25','Under25']].values; PO=(io/io.sum(1,keepdims=True))[:,0]
d['pH'],d['pD'],d['pA'],d['pO']=P[:,0],P[:,1],P[:,2],PO
hs=d.FTHome.astype(int).clip(0,G-1).values; as_=d.FTAway.astype(int).clip(0,G-1).values
train=(d.MatchDate<'2021-07-01').values; test=~train
print("train",train.sum(),"test",test.sum())

def grid(rho, lo=0.15, hi=4.0, step=0.025):
    L=np.arange(lo,hi,step); lh,la=np.meshgrid(L,L,indexing='ij'); lh=lh.ravel(); la=la.ravel()
    ph=poisson.pmf(np.arange(G)[None,:],lh[:,None]); pa=poisson.pmf(np.arange(G)[None,:],la[:,None])
    M=ph[:,:,None]*pa[:,None,:]
    M[:,0,0]*=1-lh*la*rho; M[:,0,1]*=1+lh*rho; M[:,1,0]*=1+la*rho; M[:,1,1]*=1-rho
    M=np.clip(M,0,None); M/=M.sum((1,2),keepdims=True)
    i,j=np.indices((G,G))
    H=(M*(i>j)).sum((1,2)); A=(M*(i<j)).sum((1,2)); O=(M*((i+j)>=3)).sum((1,2))
    return lh,la,M,H,A,O

def fit(rho, use_ou=True, fixed_total=2.8):
    lh,la,M,H,A,O=grid(rho)
    if use_ou:
        feats=np.c_[H,A,O]; q=np.c_[d.pH,d.pA,d.pO]
        idx=cKDTree(feats).query(q)[1]
    else:
        m=np.abs(lh+la-fixed_total)<0.0126
        feats=np.c_[H[m],A[m]]; q=np.c_[d.pH,d.pA]
        idx=np.where(m)[0][cKDTree(feats).query(q)[1]]
    return M[idx]   # n x G x G

def pts(pick_h,pick_a):
    s=lambda a,b:np.sign(a-b)
    ex=(pick_h==hs)&(pick_a==as_); r=s(pick_h,pick_a)==s(hs,as_)
    return np.where(ex,5,np.where(r,2,0))

def picks(M):
    i,j=np.indices((G,G)); out=np.sign(i-j)
    R=np.stack([(M*(out==k)).sum((1,2)) for k in (-1,0,1)],1)  # A,D,H
    EP=3*M+2*R[:,(out+1)]  # n x G x G
    EP=EP.reshape(len(M),-1); k=EP.argmax(1)
    return k//G,k%G, EP.max(1)

def loglik(M,mask): return np.log(M[np.arange(len(M)),hs,as_][mask]+1e-12).mean()

res={}
def report(name,M):
    ph,pa,ep=picks(M); p=pts(ph,pa)
    res[name]=p
    print(f"{name:34s} test pts/match {p[test].mean():.4f}  pred {ep[test].mean():.4f}  logL {loglik(M,test):.4f}  train pts {p[train].mean():.4f}")
    return ph,pa

report("A guessed total 2.8, rho -0.06", fit(-0.06,use_ou=False))
report("B real O/U, rho -0.06", fit(-0.06))
# fit rho on train by likelihood
best=None
for rho in np.arange(-0.20,0.051,0.025):
    M=fit(rho); ll=loglik(M,train)
    print(f"  rho {rho:+.3f} trainlogL {ll:.5f}")
    if best is None or ll>best[1]: best=(rho,ll)
print("best rho",best)
Mb=fit(best[0]); report(f"C real O/U, rho {best[0]:+.3f}",Mb)
np.save('/home/claude/bt/Mb.npy',Mb)
# baselines
fav=np.where(d.pH.values>=d.pA.values,1,-1)
report_p=lambda n,h,a:(res.__setitem__(n,pts(h,a)),print(f"{n:34s} test pts/match {res[n][test].mean():.4f}"))
report_p("Fav 2-1 always",np.where(fav==1,2,1),np.where(fav==1,1,2))
report_p("Fav 1-0 always",np.where(fav==1,1,0),np.where(fav==1,0,1))
report_p("1-1 always",np.ones(len(d),int),np.ones(len(d),int))
base=res[f"C real O/U, rho {best[0]:+.3f}"]
for k,v in res.items():
    dd=(v-base)[test]; print(f"  diff vs C: {k:34s} {dd.mean():+.4f} ± {dd.std()/np.sqrt(len(dd)):.4f}")
