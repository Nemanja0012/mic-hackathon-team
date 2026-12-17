import os as _os,sys as _sys; _sys.path.insert(0,_os.path.dirname(_os.path.abspath(__file__)))
import sys,os,json,time,numpy as np,cv2
cv2.setNumThreads(1)
from pipe import Spec,dog_energy
from feats import gblur
B=None
def rootof(task,seed):
    for r in ("proto/p2/","proto/","proto/live/"):
        if os.path.exists(B+r+"%s_seed%d/capture.json"%(task,seed)): return B+r
def spec_of(task,seed): return Spec(task,seed,root=rootof(task,seed))
HSL=[-30,2,30,58,90]
# ---------------- E21-B raw WD stack / differential focus ----------------
def raw_build(task,seed,force=False):
    fn=B+"sprint/features_raw/%s_seed%d.npz"%(task,seed)
    if os.path.exists(fn) and not force: return fn
    t0=time.time(); sp=spec_of(task,seed); px=sp.px; F=[]; names=[]
    def add(n,a): names.append(n); F.append(a.astype(np.float16))
    for det in ("SE2","InLens"):
        S=sp.stack(120,det,HSL); mu=np.mean([s.mean() for s in S]); sd=np.mean([s.std() for s in S])+1e-6; Z=[(s-mu)/sd for s in S]      # stack-wide normalisation: keeps defocus contrast
        E=[e for e in dog_energy(Z,0.4/px)]; m=np.mean([e.mean() for e in E]); E=[e/m for e in E]
        for sc in (1.5,4.0):
            Ea=[gblur(e,sc/px) for e in E]; L=np.log(np.stack(Ea)+1e-3)
            for k in range(5): add("raw_%s_logE%.1f_f%d"%(det,sc,k),L[k])
            for k in range(4): add("raw_%s_dlogE%.1f_%d"%(det,sc,k),L[k+1]-L[k])
            w=np.stack(Ea); w=w/(w.sum(0)+1e-9); hh=np.array(HSL,np.float32)[:,None,None]; cen=(w*hh).sum(0); add("raw_%s_cen%.1f"%(det,sc),cen); add("raw_%s_spread%.1f"%(det,sc),np.sqrt((w*(hh-cen)**2).sum(0))); add("raw_%s_peakw%.1f"%(det,sc),w.max(0))
        for k in range(4):
            d=Z[k+1]-Z[k]; add("raw_%s_sd%d"%(det,k),gblur(d,1.0/px)); add("raw_%s_ad%d"%(det,k),gblur(np.abs(d),1.0/px))
        r20=sp.img("ap20_%s_h+30"%det); r20=(r20-r20.mean())/(r20.std()+1e-6); a120=Z[2]
        for sc in (1.0,4.0): add("raw_%s_ap20m120_%.1f"%(det,sc),gblur(r20-a120,sc/px))
    np.savez(fn,F=np.stack(F,0),names=np.array(names)); return fn
# ---------------- E21-A Fourier profile likelihood ----------------
def fourier_build(task,seed,W=None,stride=16,force=False,tag=""):
    px_um={"S2-c":0.196,"S2-d":0.049}[task]
    Ws=W or ({"S2-c":(32,64),"S2-d":(128,256)}[task])
    fn=B+"sprint/features_fourier/%s_seed%d%s.npz"%(task,seed,tag)
    if os.path.exists(fn) and not force: return fn
    t0=time.time(); sp=spec_of(task,seed); px=sp.px; H,Wd=768,1024; grid=np.arange(-20.0,90.5,1.5); hs=np.array(HSL,float); F=[];names=[]
    def add(n,a): names.append(n); F.append(a.astype(np.float16))
    LL={}
    for w in Ws:
        yy=np.arange(w//2,H-w//2+1,stride); xx=np.arange(w//2,Wd-w//2+1,stride); win=np.outer(np.hanning(w),np.hanning(w)).astype(np.float32)
        f2=np.fft.fftfreq(w)[:,None]**2+np.fft.rfftfreq(w)[None,:]**2; mask=(f2>=(2/w)**2)&(f2<=0.16**2); q=f2[mask]
        tot=0
        for det in ("SE2","InLens"):
            st=np.stack(sp.stack(120,det,HSL)); alpha=sp.fr["ap120_%s_h+30"%det]["alpha_mrad"]*1e-3
            from numpy.lib.stride_tricks import sliding_window_view
            V=sliding_window_view(st,(w,w),axis=(1,2))[:,::stride,::stride]            # (5,ny,nx,w,w) strided windows (views)
            k=np.exp(-2*np.pi**2*((alpha/2*(grid[:,None]-hs[None,:])/px)**2)[:,:,None]*q[None,None,:]); k=(k/np.sqrt(np.maximum((k*k).sum(1,keepdims=True),1e-30))).astype(np.float32)
            ny,nx=V.shape[1],V.shape[2]; Pn=ny*nx; kk=k.transpose(2,1,0).astype(np.complex64); vals=np.zeros((Pn,len(grid)),np.float32); CH=max(8,int(6e7//(5*w*w)))
            from scipy.fft import rfft2
            for c0 in range(0,Pn,CH):
                ii=np.arange(c0,min(Pn,c0+CH)); iy,ix=ii//nx,ii%nx; Pm=np.stack([V[:,y,x] for y,x in zip(iy,ix)],1).astype(np.float32)   # (5,c,w,w)
                Pm=Pm-Pm.mean(axis=(-1,-2),keepdims=True); Fq=rfft2(Pm*win,axes=(-2,-1))[:,:,mask].astype(np.complex64); a=Fq.transpose(2,1,0)
                vals[c0:c0+len(ii)]=(np.abs(np.matmul(a,kk))**2).sum(0)
            vals=vals/(vals.mean()+1e-12); tot=tot+vals
        tot=tot/2; LL[w]=(tot,ny,nx,yy,xx)
        P,g=tot.shape; k0=tot.argmax(1); kc=np.clip(k0,1,g-2); r=np.arange(P); a_,b_,c_=tot[r,kc-1],tot[r,kc],tot[r,kc+1]; den=a_-2*b_+c_; off=np.where(den<-1e-9,0.5*(a_-c_)/np.where(den<-1e-9,den,1),0); off=np.clip(off,-1,1)*((k0>0)&(k0<g-1))
        best=grid[k0]+off*1.5; mx=tot.max(1)
        sep=np.abs(grid[None,:]-best[:,None])>=6.0; t2=np.where(sep,tot,-1); m2=t2.max(1); d2=grid[t2.argmax(1)]
        pr=np.exp((tot-mx[:,None])*8.0/ (tot.std(1,keepdims=True)+1e-9)); pr=pr/pr.sum(1,keepdims=True); mean_ld=(pr*grid[None]).sum(1); ent=-(pr*np.log(pr+1e-12)).sum(1)
        half=(tot>=0.5*mx[:,None]).sum(1)*1.5
        stats={"best":best,"second":d2-best,"margin":mx-m2,"ratio2":m2/(mx+1e-12),"peakw":half,"lmean":mean_ld-best,"entropy":ent,"peakval":np.log(mx+1e-9)}
        for nme,v in stats.items():
            m=v.reshape(ny,nx).astype(np.float32); big=cv2.resize(m,(nx*stride,ny*stride),interpolation=cv2.INTER_LINEAR)
            full=np.zeros((H,Wd),np.float32); y0=w//2-stride//2; x0=w//2-stride//2          # place patch-centre grid onto the full frame, replicate edges
            full=np.pad(big,((y0,H-y0-big.shape[0]),(x0,Wd-x0-big.shape[1])),mode="edge")[:H,:Wd]
            if nme=="best": full=full-full.mean()
            add("fou_%s_w%d"%(nme,w),full)
    np.savez(fn,F=np.stack(F,0),names=np.array(names),t=time.time()-t0); return fn

# ---------------- fine-scale (pixel-sigma) + one-sided (asymmetric) features ----------------
def _norm(a): return (a-a.mean())/(a.std()+1e-6)
def fine_build(task,seed,force=False):
    fn=B+"sprint/features_fine/%s_seed%d.npz"%(task,seed)
    if os.path.exists(fn) and not force: return fn
    sp=spec_of(task,seed); px=sp.px; app=sp.app(); F=[];names=[]
    def add(n,a): names.append(n); F.append(a.astype(np.float16))
    ab=sum(app[k] for k in "ABCD"); ch={"inl":app["InLens"],"se2":app["SE2"],"absum":ab,"A":app["A"],"B":app["B"],"C":app["C"],"D":app["D"]}
    for k,im in ch.items():
        z=_norm(im); add("f_%s_raw"%k,z); g={s:cv2.GaussianBlur(z,(0,0),s) for s in (0.5,1,2,4,8)}
        for s,v in g.items(): add("f_%s_g%.1fpx"%(k,s),v)
        if k in("inl","se2","absum"):
            for a,b in ((0.5,1),(1,2),(2,4)): add("f_%s_dog%.1f_%.1f"%(k,a,b),g[a]-g[b])
            gy,gx=np.gradient(g[1]); add("f_%s_gm1"%k,np.hypot(gx,gy))
            for s in (1,2): add("f_%s_lap%d"%(k,s),cv2.Laplacian(g[s],cv2.CV_32F))
    for dn,(a,b) in {"abx":("A","D"),"aby":("A","B")}.items(): pass
    gx_=(app["A"]+app["D"]-app["B"]-app["C"])/(ab+1.0); gy_=(app["A"]+app["B"]-app["C"]-app["D"])/(ab+1.0)
    for nm,v in (("gx",gx_),("gy",gy_)):
        z=_norm(v); 
        for s in (0.5,2): add("f_absd_%s_g%.1fpx"%(nm,s),cv2.GaussianBlur(z,(0,0),s))
    # one-sided features from the classical depth map (observable)
    Fb=np.load(B+"sprint/features/%s_seed%d.npz"%(task,seed)); nb=list(Fb["names"]); cl=Fb["F"][nb.index("dual_fus_or")].astype(np.float32); inl=cv2.GaussianBlur(_norm(app["InLens"]),(0,0),0.4/px)
    g=cv2.GaussianBlur(cl,(0,0),1.5/px); gy,gx=np.gradient(g); gm=np.hypot(gx,gy)+1e-6; nx,ny=gx/gm,gy/gm; add("a_gradmag_cl",gm)
    H,W=cl.shape; yy,xx=np.mgrid[0:H,0:W].astype(np.float32)
    def samp(a,d,sgn): return cv2.remap(a,xx+sgn*d/px*nx,yy+sgn*d/px*ny,cv2.INTER_LINEAR,borderMode=cv2.BORDER_REFLECT)
    for d in (0.75,1.5,3.0):
        hp_,hm_=samp(cl,d,1),samp(cl,d,-1); up=np.maximum(hp_,hm_); lo=np.minimum(hp_,hm_); add("a_up%.2f"%d,up-cl); add("a_lo%.2f"%d,lo-cl); add("a_jump%.2f"%d,up-lo)
        ip,im_=samp(inl,d,1),samp(inl,d,-1); sel=hp_>=hm_; add("a_inl_up%.2f"%d,np.where(sel,ip,im_)); add("a_inl_lo%.2f"%d,np.where(sel,im_,ip)); add("a_inl_diff%.2f"%d,np.abs(ip-im_))
    np.savez(fn,F=np.stack(F,0),names=np.array(names)); return fn
def onesided_from(pred,px,tag,gm_src,ds=(0.75,1.5,3.0)):
    """one-sided (up/low) descriptors of an arbitrary height map `pred` (e.g. OOF HGB), oriented by the normal of the classical depth map gm_src=(nx,ny)"""
    nx,ny=gm_src; H,W=pred.shape; yy,xx=np.mgrid[0:H,0:W].astype(np.float32); out=[];nm=[]
    for d in ds:
        a=cv2.remap(pred,xx+d/px*nx,yy+d/px*ny,cv2.INTER_LINEAR,borderMode=cv2.BORDER_REFLECT); b=cv2.remap(pred,xx-d/px*nx,yy-d/px*ny,cv2.INTER_LINEAR,borderMode=cv2.BORDER_REFLECT)
        up=np.maximum(a,b); lo=np.minimum(a,b); out+= [up-pred,lo-pred,up-lo]; nm+=["%s_up%.2f"%(tag,d),"%s_lo%.2f"%(tag,d),"%s_jump%.2f"%(tag,d)]
    return out,nm
