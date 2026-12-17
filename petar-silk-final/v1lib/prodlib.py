import os as _os,sys as _sys; _sys.path.insert(0,_os.path.dirname(_os.path.abspath(__file__)))
"""Production inference (no truth): ProdSpec never reads wd_true; features -> Big (+HF residual)."""
import sys,os,json,time,pickle,numpy as np,cv2
cv2.setNumThreads(1)
import pipe,feats,fast,e21lib
fast.patch(feats)
class ProdSpec(pipe.Spec):
    def __init__(s,task,seed,root):
        d=root+"%s_seed%d/"%(task,seed); s.dir=d; s.task,s.seed=task,seed; c=json.load(open(d+"capture.json")); s.cap=c; s.wd0=c["start"]["wd0_m"]; s.px=c["start"]["pixel_m"]*1e6
        s.fr={f["name"]:f for f in c["frames"]}; s.hrel=np.zeros((768,1024),np.float32); s._c={}
e21lib.spec_of=lambda task,seed,root=None: ProdSpec(task,seed,PRODROOT)
PRODROOT=None
def derived(cl,p,px):
    pc=(p-p.mean()).astype(np.float32); out=[pc,pc-cv2.GaussianBlur(pc,(0,0),max(1.0,0.5/px)),pc-cv2.GaussianBlur(pc,(0,0),1.5/px),pc-cv2.GaussianBlur(pc,(0,0),4/px)]
    gy,gx=np.gradient(cv2.GaussianBlur(pc,(0,0),max(1.0,0.5/px))); out+=[np.hypot(gx,gy),cv2.Laplacian(cv2.GaussianBlur(pc,(0,0),1.0/px),cv2.CV_32F),pc-cl]
    g=cv2.GaussianBlur(cl,(0,0),1.5/px); gy2,gx2=np.gradient(g); gm=np.hypot(gx2,gy2)+1e-6; o,_=e21lib.onesided_from(pc,px,"b0",(gx2/gm,gy2/gm)); return np.stack(out+o,0).astype(np.float16)
def build_features(task,seed,root,fdir=None):
    """returns dict of arrays for model input and timing; uses ProdSpec (no truth)"""
    global PRODROOT; PRODROOT=root; T={}; t=time.time()
    if fdir: feats.FDIR=fdir; os.makedirs(fdir,exist_ok=True)
    sp=ProdSpec(task,seed,root); fn=feats.build(sp,force=True); T["feats_base_s"]=time.time()-t; t=time.time()
    e21lib.B=e21lib.B; 
    return fn,T
def assemble(task,seed,names_keep,fdir):
    import model
    z=np.load(fdir+"%s_seed%d.npz"%(task,seed)); F=z["F"]; names=[str(n) for n in z["names"]]; c=model.cols(names,("detector","focus","geometry")); nb=[names[i] for i in c]
    r=np.load(e21lib.B+"sprint/features_raw/%s_seed%d.npz"%(task,seed)); fi=np.load(e21lib.B+"sprint/features_fine/%s_seed%d.npz"%(task,seed))
    X=np.concatenate([F[c],r["F"],fi["F"]],0); nm=nb+[str(n) for n in r["names"]]+[str(n) for n in fi["names"]]
    cl=F[names.index("dual_fus_or")].astype(np.float32); return X,nm,cl,float(z["abs_mean"])
