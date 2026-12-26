import numpy as np, pandas as pd
from scipy.spatial import cKDTree
from scipy.stats import poisson
G=10
d=pd.read_csv('/home/claude/data_ext/cfmd/data/Matches.csv',low_memory=False)
d=d[d.Division.isin(['E0','E1','E2','E3','SC0'])].dropna(subset=['OddHome','OddDraw','OddAway','FTHome','FTAway']).copy()
d=d[(d[['OddHome','OddDraw','OddAway']]>1.01).all(axis=1)].reset_index(drop=True)
d['dt']=pd.to_datetime(d.MatchDate); d['season']=np.where(d.dt.dt.month>=7,d.dt.dt.year,d.dt.dt.year-1)
inv=1/d[['OddHome','OddDraw','OddAway']].values; P=inv/inv.sum(1,keepdims=True)
d['pH'],d['pA']=P[:,0],P[:,2]
hasou=((d.Over25>1.01)&(d.Under25>1.01)).values
io=1/d[['Over25','Under25']].values; d['pO']=np.where(hasou,(io/io.sum(1,keepdims=True))[:,0],np.nan)
d['tg']=d.FTHome+d.FTAway
# league avg goals from previous 2 seasons (no look-ahead)
la=d.groupby(['Division','season']).tg.mean()
def prevavg(r):
    v=[la.get((r.Division,r.season-k)) for k in (1,2)]; v=[x for x in v if x is not None and not np.isnan(x)]
    return np.mean(v) if v else 2.65
key=d[['Division','season']].drop_duplicates()
key['T']=[prevavg(r) for r in key.itertuples()]
d=d.merge(key,on=['Division','season'],how='left')
hs=d.FTHome.astype(int).clip(0,G-1).values; as_=d.FTAway.astype(int).clip(0,G-1).values

def grid(rho,step=0.025):
    L=np.arange(0.15,4.0,step); lh,la_=np.meshgrid(L,L,indexing='ij'); lh=lh.ravel(); la_=la_.ravel()
    ph=poisson.pmf(np.arange(G)[None,:],lh[:,None]); pa=poisson.pmf(np.arange(G)[None,:],la_[:,None])
    M=ph[:,:,None]*pa[:,None,:]
    M[:,0,0]*=1-lh*la_*rho; M[:,0,1]*=1+lh*rho; M[:,1,0]*=1+la_*rho; M[:,1,1]*=1-rho
    M=np.clip(M,0,None); M/=M.sum((1,2),keepdims=True)
    i,j=np.indices((G,G)); 
    return lh,la_,M,(M*(i>j)).sum((1,2)),(M*(i<j)).sum((1,2)),(M*((i+j)>=3)).sum((1,2))
i_,j_=np.indices((G,G)); OUT=np.sign(i_-j_)
def bestpick(M):
    R=np.stack([(M*(OUT==k)).sum((1,2)) for k in (-1,0,1)],1)
    EP=(3*M+2*R[:,OUT+1]).reshape(len(M),-1); k=EP.argmax(1); return k//G,k%G
def pick_ou(rho,rows):
    lh,la_,M,H,A,O=grid(rho); idx=cKDTree(np.c_[H,A,O]).query(np.c_[d.pH,d.pA,d.pO][rows])[1]
    return bestpick(M[idx])
def pick_total(rho,rows,T):
    lh,la_,M,H,A,O=grid(rho); out_h=np.zeros(rows.sum(),int); out_a=np.zeros(rows.sum(),int)
    Tr=np.round(np.broadcast_to(T,(len(d),))[rows]/0.05)*0.05; q=np.c_[d.pH,d.pA][rows]
    for t in np.unique(Tr):
        m=np.abs(lh+la_-t)<0.0126; sel=Tr==t
        idx=np.where(m)[0][cKDTree(np.c_[H[m],A[m]]).query(q[sel])[1]]
        h,a=bestpick(M[idx]); out_h[sel]=h; out_a[sel]=a
    return out_h,out_a
def pts(h,a,rows):
    H,A=hs[rows],as_[rows]
    return np.where((h==H)&(a==A),5,np.where(np.sign(h-a)==np.sign(H-A),2,0))
allr=np.ones(len(d),bool)
S={}
S['old: guessed 2.8, rho -0.06']=pts(*pick_total(-0.06,allr,2.8),allr)
S['1X2 + league-avg total, rho -0.025']=pts(*pick_total(-0.025,allr,d['T'].values),allr)
new=S['1X2 + league-avg total, rho -0.025'].copy()
h,a=pick_ou(-0.025,hasou); new[hasou]=pts(h,a,hasou)
S['NEW: 1X2 + real O/U (fallback avg)']=new
fav=np.where(d.pH>=d.pA,1,-1)
S['fav 2-1']=pts(np.where(fav==1,2,1),np.where(fav==1,1,2),allr)
S['fav 1-0']=pts(np.where(fav==1,1,0),np.where(fav==1,0,1),allr)
# 'pundit' style: always home 2-1
S['home 2-1 always']=pts(np.full(len(d),2),np.full(len(d),1),allr)
d['era']=pd.cut(d.season,[1999,2004,2009,2014,2019,2026],labels=['2000-04','2005-09','2010-14','2015-19','2020-26'])
T=pd.DataFrame({k:v for k,v in S.items()}); T['Division']=d.Division; T['era']=d.era; T['hasou']=hasou
print("ALL matches",len(d))
print((T.drop(columns=['Division','era','hasou']).mean()*6).round(2).to_string())
print("\nPer round (x6) by era:"); print((T.groupby('era',observed=True)[list(S)].mean()*6).round(2).T.to_string())
print("\nPer round (x6) by league:"); print((T.groupby('Division')[list(S)].mean()*6).round(2).T.to_string())
b=S['NEW: 1X2 + real O/U (fallback avg)']
for k in S:
    dd=S[k]-b; print(f"  {k:40s} vs NEW per round {6*dd.mean():+.3f} ± {6*dd.std()/np.sqrt(len(dd)):.3f}")
m=hasou; dd=(S['NEW: 1X2 + real O/U (fallback avg)']-S['1X2 + league-avg total, rho -0.025'])[m]
print(f"  O/U value on {m.sum()} matches with O/U: {6*dd.mean():+.3f} ± {6*dd.std()/np.sqrt(m.sum()):.3f} per round")
