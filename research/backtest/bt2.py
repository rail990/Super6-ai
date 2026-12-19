exec(open('backtest.py').read().split('res={}')[0])
res={}
def ev(name,M,quiet=False):
    ph,pa,ep=picks(M); p=pts(ph,pa); res[name]=p
    print(f"{name:42s} test {p[test].mean():.4f}  logL {loglik(M,test):.4f}  train {p[train].mean():.4f}")
    return p
Mb=fit(-0.025); base=ev("C base (O/U, rho -0.025)",Mb)
# 1) score-cell calibration factors learned on train
def cellfac(M,mask,shrink=200):
    obs=np.zeros((G,G)); np.add.at(obs,(hs[mask],as_[mask]),1)
    exp=M[mask].sum(0)
    return (obs+shrink*exp/exp.sum()*0+shrink)/(exp+shrink)  # shrink toward 1
F=cellfac(Mb,train); 
print(np.round(F[:5,:5],3))
Mc=Mb*F; Mc/=Mc.sum((1,2),keepdims=True); ev("D cell-calibrated",Mc)
# 2) conditional calibration by favourite strength bucket
fav=np.maximum(d.pH.values,d.pA.values)
bins=np.digitize(fav,[0.4,0.5,0.6,0.7])
Md=Mb.copy()
for b in range(5):
    tr=train&(bins==b); 
    Fb=cellfac(Mb,tr,shrink=100); m=bins==b
    Md[m]=Mb[m]*Fb
Md/=Md.sum((1,2),keepdims=True); ev("E cell-calibrated by fav bucket",Md)
# 3) kNN empirical blend
from scipy.spatial import cKDTree
X=np.c_[d.pH,d.pA,d.pO]; tri=np.where(train)[0]; tree=cKDTree(X[tri])
for K,w in [(200,0.3),(400,0.5),(800,0.5)]:
    _,nb=tree.query(X,k=K)
    E=np.zeros((len(d),G,G))
    for kk in range(K):
        idx=tri[nb[:,kk]]; E[np.arange(len(d)),hs[idx],as_[idx]]+=1/K
    Mk=(1-w)*Mb+w*E
    # note: train rows include themselves; only test is honest
    ev(f"F kNN K={K} w={w}",Mk)
for k,v in res.items():
    dd=(v-base)[test]; print(f"  vs C: {k:42s} {dd.mean():+.4f} ± {dd.std()/np.sqrt(len(dd)):.4f}")
