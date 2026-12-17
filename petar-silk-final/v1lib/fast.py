import os as _os,sys as _sys; _sys.path.insert(0,_os.path.dirname(_os.path.abspath(__file__)))
"""Numerically equivalent accelerations of pipe.pick_peak / pipe.oriented (E19-C). Import AFTER feats and call patch()."""
import numpy as np, cv2
from concurrent.futures import ThreadPoolExecutor
import pipe
def _arg(V,mode):
    n=V.shape[0]; best=V[0].copy(); k=np.zeros(best.shape,np.int64)
    for i in range(1,n):
        m=(V[i]>best) if mode=="max" else (V[i]<best); best[m]=V[i][m]; k[m]=i      # strict compare = first occurrence, same as argmax/argmin
    return k
def pick_peak(V,hs,mode="max"):
    V=np.stack(V) if isinstance(V,list) else V; n=V.shape[0]; k=_arg(V,mode); hs=np.asarray(hs,float)
    kc=np.clip(k,1,n-2); r,c=np.indices(k.shape); a,b,cc=V[kc-1,r,c],V[kc,r,c],V[kc+1,r,c]; den=a-2*b+cc; ok=(den<-1e-9) if mode=="max" else (den>1e-9); ok&=(k>0)&(k<n-1)
    off=np.where(ok,0.5*(a-cc)/np.where(ok,den,1),0.0); off=np.clip(off,-1,1); step=np.where(off>=0,hs[np.minimum(kc+1,n-1)]-hs[kc],hs[kc]-hs[np.maximum(kc-1,0)])
    return hs[k]+np.where(ok,off*np.abs(step),0.0)
def oriented(E,theta,coh,L,W,nang=12,coh_thr=0.4,iso_sigma=8.0,workers=12):
    bins=np.round(theta/(np.pi/nang)).astype(int)%nang; out=[np.zeros_like(E[0]) for _ in E]
    with ThreadPoolExecutor(workers) as ex:
        iso=list(ex.map(lambda e:pipe.G(e,iso_sigma),E)); jobs=[]
        for j in range(nang):
            m=(bins==j)&(coh>coh_thr)
            if not m.any(): continue
            ker=pipe.kernel(L,W,j*np.pi/nang)
            for i,e in enumerate(E): jobs.append((i,m,ker,e))
        def run(job):
            i,m,ker,e=job; r=cv2.filter2D(e,-1,ker,borderType=cv2.BORDER_REFLECT); return i,m,r[m]
        for i,m,v in ex.map(run,jobs): out[i][m]=v
    m=coh<=coh_thr
    for i in range(len(E)): out[i][m]=iso[i][m]
    return out
def patch(feats):
    feats.pick_peak=pick_peak; feats.oriented=oriented
