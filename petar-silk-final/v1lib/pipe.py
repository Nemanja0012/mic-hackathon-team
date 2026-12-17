import os as _os,sys as _sys; _sys.path.insert(0,_os.path.dirname(_os.path.abspath(__file__)))
"""Unified CPU pipeline for S2 silk (S2-c/S2-d) on protocol-P1 data. Physical units (um) for all spatial parameters. Truth only for evaluation/targets."""
import os; os.environ.setdefault("OMP_NUM_THREADS","4")
import numpy as np, cv2, json, time
from scipy import ndimage as ndi
P1=None; ld=lambda p:np.load(p).astype(np.float32); G=lambda a,s:ndi.gaussian_filter(a,s)
HS=[-30,-12,-5,2,9,16,23,30,37,44,51,58,65,72,90]
class Spec:
    def __init__(s,task,seed,root=None):
        d=(root or P1)+"%s_seed%d/"%(task,seed); s.dir=d; s.task,s.seed=task,seed; c=json.load(open(d+"capture.json")); s.cap=c; s.wd0=c["start"]["wd0_m"]; s.px=c["start"]["pixel_m"]*1e6   # um/px
        s.fr={f["name"]:f for f in c["frames"]}; wt=ld(d+"wd_true_m.npy").astype(np.float64); s.h=(s.wd0-wt)*1e6; s.hrel=s.h-s.h.mean(); s._c={}
    def img(s,n):
        if n not in s._c: s._c[n]=ld(s.dir+n+".npy")
        return s._c[n]
    def stack(s,ap,det,hs=HS): return [s.img("ap%d_%s_h%+d"%(ap,det,h)) for h in hs]
    def app(s): return {"InLens":s.img("ap20_InLens_h+30"),"SE2":s.img("ap20_SE2_h+30"),**{k:s.img("ap20_absd%s_h+30"%k) for k in "ABCD"}}
    def alpha(s,ap): return s.fr["ap%d_InLens_h+30"%ap if ap==20 else "ap%d_InLens_h+30"%ap]["alpha_mrad"]*1e-3 if ("ap%d_InLens_h+30"%ap) in s.fr else s.fr["ap%d_InLens_h+30"%ap]["alpha_mrad"]*1e-3
    def clock(s,names): return float(sum(s.fr[n]["frame_clock_s"] for n in names))
def px_of(sig_um,spec): return sig_um/spec.px
# ---------------- evaluation (official-style: one global offset, full field) ----------------
def boundary_truth(ht,px_um,T=4.0,size_um=1.0):
    k=max(3,int(round(size_um/px_um))|1); rng=ndi.maximum_filter(ht,k)-ndi.minimum_filter(ht,k); return rng>T
def evaluate(hp,spec,near=None):
    e=(hp-spec.hrel)-(hp-spec.hrel).mean(); e2=e**2; out=dict(rms=float(np.sqrt(e2.mean())),corr=float(np.corrcoef(hp.ravel(),spec.hrel.ravel())[0,1]))
    if near is not None: out.update(rms_near=float(np.sqrt(e2[near].mean())),rms_away=float(np.sqrt(e2[~near].mean())),frac_near=float(e2[near].sum()/e2.sum()))
    return out
def abs_err(hp_abs,spec): return float(np.sqrt(np.mean((hp_abs-spec.h)**2)))
# ---------------- depth pickers with correct endpoint handling ----------------
def pick_peak(V,hs,mode="max"):
    """V: (n,H,W) score volume; mode max (log-energy) or min (cost). Parabolic refinement only at interior samples (endpoints keep the sample position)."""
    V=np.stack(V) if isinstance(V,list) else V; n=V.shape[0]; k=V.argmax(0) if mode=="max" else V.argmin(0); hs=np.asarray(hs,float)
    kc=np.clip(k,1,n-2); r,c=np.indices(k.shape); a,b,cc=V[kc-1,r,c],V[kc,r,c],V[kc+1,r,c]; den=a-2*b+cc; ok=(den<-1e-9) if mode=="max" else (den>1e-9); ok&=(k>0)&(k<n-1)
    off=np.where(ok,0.5*(a-cc)/np.where(ok,den,1),0.0); off=np.clip(off,-1,1); step=np.where(off>=0,hs[np.minimum(kc+1,n-1)]-hs[kc],hs[kc]-hs[np.maximum(kc-1,0)])
    return hs[k]+np.where(ok,off*np.abs(step),0.0)
def dog_energy(S,sig_px): return [(G(x,sig_px)-G(x,2*sig_px))**2 for x in S]
def stack_norm(E): m=np.mean([e.mean() for e in E]); return [e/m for e in E]            # stack-wide normalisation (keeps across-WD contrast variation)
def agg_uniform(E,win_px): return [ndi.uniform_filter(e,int(win_px)|1) for e in E]
def agg_gauss(E,s): return [G(e,s) for e in E]
def box(a,r): return cv2.boxFilter(a,-1,(2*r+1,2*r+1),borderType=cv2.BORDER_REFLECT)
# ---------------- structure tensor ----------------
def struct_tensor(img,sd,si): g=G(img,sd); gy,gx=np.gradient(g); return G(gx*gx,si),G(gx*gy,si),G(gy*gy,si)
def orient_coh(J): jxx,jxy,jyy=J; th=0.5*np.arctan2(2*jxy,jxx-jyy); return (th+np.pi/2)%np.pi,np.sqrt((jxx-jyy)**2+4*jxy**2)/(jxx+jyy+1e-9)
def fused_orientation(app,spec,sd_um=0.4,si_um=0.8):
    sd,si=sd_um/spec.px,si_um/spec.px; J=[]
    for a in (app["InLens"],app["SE2"],sum(app[k] for k in "ABCD")): j=struct_tensor(a,sd,si); n=(j[0]+j[2]).mean(); J.append(tuple(x/n for x in j))
    return orient_coh(tuple(sum(c) for c in zip(*J)))
def kernel(L,W,th):
    k=int(2*np.ceil(3*L)+1); y,x=np.mgrid[-(k//2):k//2+1,-(k//2):k//2+1].astype(np.float32); c,s=np.cos(th),np.sin(th); u=c*x+s*y; v=-s*x+c*y; ker=np.exp(-0.5*((u/L)**2+(v/W)**2)); return ker/ker.sum()
def oriented(E,theta,coh,L,W,nang=12,coh_thr=0.4,iso_sigma=8.0):
    bins=np.round(theta/(np.pi/nang)).astype(int)%nang; out=[np.zeros_like(E[0]) for _ in E]; iso=[G(e,iso_sigma) for e in E]
    for j in range(nang):
        m=(bins==j)&(coh>coh_thr)
        if not m.any(): continue
        ker=kernel(L,W,j*np.pi/nang)
        for i,e in enumerate(E): out[i][m]=cv2.filter2D(e,-1,ker,borderType=cv2.BORDER_REFLECT)[m]
    m=coh<=coh_thr
    for i in range(len(E)): out[i][m]=iso[i][m]
    return out
def bconf(app,spec,s_um=0.4):
    s=s_um/spec.px; d=[np.abs(G(app["InLens"],s)-G(app["InLens"],2*s)),np.abs(G(app["SE2"],s)-G(app["SE2"],2*s))]; a=G(sum(app[k] for k in "ABCD"),s); d.append(np.hypot(ndi.sobel(a,0),ndi.sobel(a,1)))
    rk=lambda a:(a.ravel().argsort().argsort().astype(np.float32)/a.size).reshape(a.shape); return np.mean([rk(x) for x in d],0)
