import os as _os,sys as _sys; _sys.path.insert(0,_os.path.dirname(_os.path.abspath(__file__)))
import sys
from pipe import *
from classic import dual_cost, ZG, hp_img
FDIR=None
SC_UM=(0.4,1.0,2.5,6.0,15.0)
def gblur(a,s):
    """fast Gaussian blur; large sigma via downsampling"""
    if s<0.3: return a
    if s>12:
        f=int(s/6); h,w=a.shape; sm=cv2.resize(a,(w//f,h//f),interpolation=cv2.INTER_AREA); sm=cv2.GaussianBlur(sm,(0,0),s/f,borderType=cv2.BORDER_REFLECT); return cv2.resize(sm,(w,h),interpolation=cv2.INTER_LINEAR)
    return cv2.GaussianBlur(a,(0,0),s,borderType=cv2.BORDER_REFLECT)
def dual_fast(spec,det,hset,ap=120):
    a1=spec.fr["ap%d_%s_h+30"%(ap,det)]["alpha_mrad"]*1e-3 if "ap%d_%s_h+30"%(ap,det) in spec.fr else spec.fr["ap%d_%s_h%+d"%(ap,det,hset[0])]["alpha_mrad"]*1e-3
    a0=spec.fr["ap20_%s_h+30"%det]["alpha_mrad"]*1e-3; px_m=spec.px*1e-6
    rh=hp_img(spec.img("ap20_%s_h+30"%det),spec); obs={h:hp_img(spec.img("ap%d_%s_h%+d"%(ap,det,h)),spec) for h in hset}; C=np.zeros((len(ZG),)+rh.shape,np.float32)
    for iz,z in enumerate(ZG):
        for h,o in obs.items():
            s1=0.5*a1*(z-h)*1e-6; s0=0.5*a0*(z-30)*1e-6; sa=np.sqrt(max(s1*s1-s0*s0,0))/px_m; C[iz]+=(o-(gblur(rh,sa) if sa>0.25 else rh))**2
    return C
def build(spec,hset=(-30,30,90),force=False):
    fn=FDIR+"%s_seed%d.npz"%(spec.task,spec.seed)
    if os.path.exists(fn) and not force: return fn
    t0=time.time(); app=spec.app(); px=spec.px; names=[]; F=[]
    def add(n,a): names.append(n); F.append(a.astype(np.float16))
    ab=sum(app[k] for k in "ABCD"); den=ab+1.0; gx=(app["A"]+app["D"]-app["B"]-app["C"])/den; gy=(app["A"]+app["B"]-app["C"]-app["D"])/den
    ims={"inl":app["InLens"],"se2":app["SE2"],"absum":ab,"abx":gx,"aby":gy}
    for k,im in ims.items():
        z=(im-im.mean())/(im.std()+1e-6); prev=None
        for s in SC_UM:
            g=gblur(z,s/px); add("%s_g%.1f"%(k,s),g)
            if prev is not None and k in("inl","se2","absum"): add("%s_dog%.1f"%(k,s),prev-g)
            prev=g
    for k in ("inl","se2","absum"):
        z=(ims[k]-ims[k].mean())/(ims[k].std()+1e-6)
        for s in (1.0,2.5):
            m=gblur(z,s/px); add("%s_std%.1f"%(k,s),np.sqrt(np.maximum(gblur(z*z,s/px)-m*m,0)))
        gy_,gx_=np.gradient(gblur(z,1.0/px)); add("%s_gm1"%k,np.hypot(gx_,gy_))
    th,coh=fused_orientation(app,spec); add("cos2th",np.cos(2*th)*coh); add("sin2th",np.sin(2*th)*coh); add("coh",coh); bc=bconf(app,spec); add("bconf",bc)
    Cs={d:dual_fast(spec,d,list(hset)) for d in ("SE2","InLens")}; Cn={d:Cs[d]/Cs[d].mean() for d in Cs}; fused=Cn["SE2"]+Cn["InLens"]
    est={}
    for dn,Cv in (("se2",Cn["SE2"]),("inl",Cn["InLens"]),("fus",fused)):
        est[dn+"_g"]=pick_peak(np.stack([gblur(v,1.2/px) for v in Cv]),ZG,"min")
        if dn=="fus":
            Co=np.stack(oriented(list(Cv),th,coh,2.7/px,0.6/px,iso_sigma=1.2/px)); est["fus_or"]=pick_peak(Co,ZG,"min")
            srt=np.partition(Co,1,axis=0); add("cost_min",srt[0]); add("cost_gap",srt[1]-srt[0]); add("cost_rel",srt[0]/(Co.mean(0)+1e-9))
    for k,v in est.items(): add("dual_"+k,v-v.mean())
    sdog=0.4/px; HSL=[-30,2,30,58,90]; E=stack_norm(dog_energy(spec.stack(120,"SE2",HSL),sdog)); lg=np.log(np.stack(oriented(E,th,coh,4.3/px,0.9/px,iso_sigma=1.6/px))+1e-6); d=pick_peak(lg,HSL); add("dog_se2_or",d-d.mean())
    np.savez(fn,F=np.stack(F,0),names=np.array(names),H=spec.hrel.astype(np.float32),px=px,abs_mean=float(est["fus_or"].mean())); print("features %s s%d: %d feats %.0fs"%(spec.task,spec.seed,len(names),time.time()-t0),flush=True); return fn
if __name__=="__main__": build(Spec(sys.argv[1],int(sys.argv[2])),force=len(sys.argv)>3)
