exec(open('backtest.py').read().split('res={}')[0])
Mb=fit(-0.025)
rng=np.random.default_rng(1); ti=np.where(test)[0]
i,j=np.indices((G,G)); out=np.sign(i-j)
def cands(k,n=4):
    M=Mb[k]; R={o:(M*(out==o)).sum() for o in (-1,0,1)}
    fl=np.argsort(M[:6,:6].ravel())[::-1][:n]
    return [(f//6,f%6,M[f//6,f%6],R[np.sign(f//6-f%6)]) for f in fl]
def best13(C):
    D=np.zeros((1,31)); D[0,0]=1; idx=np.zeros((1,0),int)
    for c in C:
        nd=[];ni=[]
        for ci,(a,b,pe,pr) in enumerate(c):
            x=np.zeros_like(D); x[:,5:]+=D[:,:-5]*pe; x[:,2:]+=D[:,:-2]*(pr-pe); x+=D*(1-pr)
            nd.append(x); ni.append(np.c_[idx,np.full(len(idx),ci)])
        D=np.vstack(nd); idx=np.vstack(ni)
    k=D[:,13:].sum(1).argmax(); return [C[m][idx[k,m]] for m in range(6)]
def act(k,a,b): return 5 if (a==hs[k] and b==as_[k]) else (2 if np.sign(a-b)==np.sign(hs[k]-as_[k]) else 0)
sEP=[];s13=[]
for r in range(1500):
    ks=rng.choice(ti,6,replace=False); C=[cands(k) for k in ks]
    ep=[max(c,key=lambda x:3*x[2]+2*x[3]) for c in C]; b=best13(C)
    sEP.append(sum(act(k,x[0],x[1]) for k,x in zip(ks,ep))); s13.append(sum(act(k,x[0],x[1]) for k,x in zip(ks,b)))
sEP=np.array(sEP);s13=np.array(s13)
for n,s in (("EP picks",sEP),("13+ picks",s13)): print(f"{n}: mean {s.mean():.2f}  P13+ {np.mean(s>=13):.3f}  P10+ {np.mean(s>=10):.3f}")
dd=s13-sEP; print("diff mean",dd.mean(),"±",dd.std()/np.sqrt(len(dd)),"  P13 diff",np.mean(s13>=13)-np.mean(sEP>=13))
