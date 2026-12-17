import os as _os,sys as _sys; _sys.path.insert(0,_os.path.dirname(_os.path.abspath(__file__)))
import sys
import numpy as np, time, json, os, glob
from sklearn.ensemble import HistGradientBoostingRegressor, ExtraTreesRegressor
from sklearn.linear_model import Ridge
FDIR=None
GROUPS={"detector":("inl_","se2_","absum_","abx_","aby_"),"focus":("dual_","dog_","cost_"),"geometry":("cos2th","sin2th","coh","bconf")}
def load(task,seed,mmap=False):
    z=np.load(FDIR+"%s_seed%d.npz"%(task,seed)); return z["F"],list(z["names"]),z["H"]
def cols(names,groups):
    keep=[i for i,n in enumerate(names) if any(n.startswith(p) for g in groups for p in GROUPS[g])]; return keep
def sample(task,seed,groups,n,rng,resid):
    F,names,H=load(task,seed); c=cols(names,groups); idx=rng.choice(H.size,n,replace=False); X=F.reshape(F.shape[0],-1)[:,idx][c].T.astype(np.float32); y=H.ravel()[idx]
    if resid: y=y-F[names.index("dual_fus_or")].ravel()[idx].astype(np.float32)
    return X,y
def make(kind,seed=0):
    if kind=="ridge": return Ridge(alpha=10.0)
    if kind=="hgb": return HistGradientBoostingRegressor(max_iter=150,max_leaf_nodes=31,learning_rate=0.08,l2_regularization=1.0,random_state=seed)
    if kind=="hgb_big": return HistGradientBoostingRegressor(max_iter=400,max_leaf_nodes=63,learning_rate=0.05,l2_regularization=1.0,random_state=seed)
    if kind=="et": return ExtraTreesRegressor(n_estimators=60,min_samples_leaf=20,max_features=0.5,n_jobs=4,random_state=seed)
def predict_full(model,task,seed,groups,resid):
    F,names,H=load(task,seed); c=cols(names,groups); X=F.reshape(F.shape[0],-1)[c].T; out=np.empty(X.shape[0],np.float32)
    for i in range(0,len(out),100000): out[i:i+100000]=model.predict(X[i:i+100000].astype(np.float32))
    p=out.reshape(H.shape)
    if resid: p=p+F[names.index("dual_fus_or")].astype(np.float32)
    return p,H
def rms(p,H): e=p-H; e=e-e.mean(); return float(np.sqrt((e**2).mean()))
def cv(task,seeds,groups=("detector","focus","geometry"),kind="hgb",resid=False,npx=40000,seed=0,tag=""):
    """leave-one-specimen-out; returns per-specimen full-field offset-invariant RMS"""
    rng=np.random.default_rng(seed); res={}; preds={}
    data={s:sample(task,s,groups,npx,rng,resid) for s in seeds}
    for te in seeds:
        tr=[s for s in seeds if s!=te]; X=np.concatenate([data[s][0] for s in tr]); y=np.concatenate([data[s][1] for s in tr]); t0=time.time(); m=make(kind,seed).fit(X,y)
        p,H=predict_full(m,task,te,groups,resid); res[te]=rms(p,H); preds[te]=p
    return res,preds
if __name__=="__main__":
    task=sys.argv[1]; seeds=[int(x) for x in sys.argv[2].split(",")]
    for kind in ("ridge","hgb"):
        for resid in (False,True):
            for g in (("focus",),("detector",),("detector","focus"),("detector","focus","geometry")):
                t0=time.time(); r,_=cv(task,seeds,g,kind,resid); print(task,kind,"resid" if resid else "direct","+".join(g),{k:round(v,2) for k,v in r.items()},"mean %.2f"%np.mean(list(r.values())),"%.0fs"%(time.time()-t0),flush=True)

# ---------------- bundles, train->dev evaluation, experiments (used by overnight_runner) ----------------
def fit_bundle(task,train_seeds,groups=("detector","focus","geometry"),kind="hgb",resid=True,npx=30000,seed=0,mode="direct"):
    """mode: direct | multiscale (independent low/mid/high regressors summed)"""
    rng=np.random.default_rng(seed); Xs=[];ys=[]
    for s in train_seeds:
        F,names,H=load(task,s); c=cols(names,groups); idx=rng.choice(H.size,npx,replace=False); Xs.append(F.reshape(F.shape[0],-1)[:,idx][c].T.astype(np.float32))
        base=F[names.index("dual_fus_or")].ravel()[idx].astype(np.float32) if resid else 0.0
        if mode=="direct": ys.append(np.stack([H.ravel()[idx]-base],1))
        else:
            import cv2; px=float(np.load(FDIR+"%s_seed%d.npz"%(task,s))["px"]); g=lambda a,sg:cv2.GaussianBlur(a,(0,0),sg/px,borderType=cv2.BORDER_REFLECT); hl=g(H,6.0); hm=g(H,0.8)-hl; hh=H-g(H,0.8)
            bl=(F[names.index("dual_fus_or")].astype(np.float32).ravel()[idx] if resid else 0.0)
            ys.append(np.stack([hl.ravel()[idx]-bl,hm.ravel()[idx],hh.ravel()[idx]],1))
    X=np.concatenate(Xs); Y=np.concatenate(ys); models=[make(kind,seed).fit(X,Y[:,j]) for j in range(Y.shape[1])]
    return dict(models=models,groups=groups,resid=resid,mode=mode,task=task,kind=kind,train=list(train_seeds),npx=npx)
def predict_from_file(M,fn):
    z=np.load(fn); F,names,H=z["F"],list(z["names"]),z["H"]; c=cols(names,M["groups"]); X=F.reshape(F.shape[0],-1)[c].T; N=X.shape[0]; out=np.zeros(N,np.float32)
    for mdl in M["models"]:
        for i in range(0,N,100000): out[i:i+100000]+=mdl.predict(X[i:i+100000].astype(np.float32))
    p=out.reshape(H.shape)
    if M["resid"]: p=p+F[names.index("dual_fus_or")].astype(np.float32)
    return p,H
def eval_bundle(M,task,dev_seeds):
    r={}
    for s in dev_seeds: p,H=predict_from_file(M,FDIR+"%s_seed%d.npz"%(task,s)); r[s]=rms(p,H)
    return r
def baseline(task,seeds,key="dual_fus_or"):
    r={}
    for s in seeds: F,names,H=load(task,s); r[s]=rms(F[names.index(key)].astype(np.float32),H)
    return r
def ensemble_eval(M,task,dev_seeds,w=0.5):
    r={}
    for s in dev_seeds:
        p,H=predict_from_file(M,FDIR+"%s_seed%d.npz"%(task,s)); F,names,_=load(task,s); d=F[names.index("dual_fus_or")].astype(np.float32); r[s]=rms(w*p+(1-w)*d,H)
    return r
