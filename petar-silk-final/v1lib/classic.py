import os as _os,sys as _sys; _sys.path.insert(0,_os.path.dirname(_os.path.abspath(__file__)))
import sys
from pipe import *
SCHED={"A(-30,30,90)":[-30,30,90],"B(-12,30,72)":[-12,30,72],"C(2,37,65)":[2,37,65],"5even(-30,2,30,58,90)":[-30,2,30,58,90],"5in(-12,9,30,51,72)":[-12,9,30,51,72],"7(-30,-5,16,30,44,65,90)":[-30,-5,16,30,44,65,90],"15all":HS}
ZG=np.arange(-20,80.1,1.5)
def hp_img(x,spec,s_um=1.6): return x-G(x,s_um/spec.px)
def dual_cost(spec,det,hset,ap=120,ref_ap=20):
    a1=spec.fr["ap%d_%s_h+30"%(ap,det)]["alpha_mrad"]*1e-3; a0=spec.fr["ap20_%s_h+30"%det]["alpha_mrad"]*1e-3; px_m=spec.px*1e-6
    rh=hp_img(spec.img("ap20_%s_h+30"%det),spec); obs={h:hp_img(spec.img("ap%d_%s_h%+d"%(ap,det,h)),spec) for h in hset}; C=np.zeros((len(ZG),)+rh.shape,np.float32)
    for iz,z in enumerate(ZG):
        for h,o in obs.items():
            s1=0.5*a1*(z-h)*1e-6; s0=0.5*a0*(z-30)*1e-6; sa=np.sqrt(max(s1*s1-s0*s0,0))/px_m; C[iz]+=(o-(G(rh,sa) if sa>0.25 else rh))**2
    return C
def run(spec,which=("dog","orient","dual"),scheds=("A(-30,30,90)","5in(-12,9,30,51,72)","15all")):
    out={}; B=boundary_truth(spec.hrel,spec.px); near=ndi.binary_dilation(B,iterations=max(1,int(round(0.6/spec.px)))); app=spec.app(); th,coh=fused_orientation(app,spec); out["_near"]=near
    sdog=0.4/spec.px
    if "dog" in which:
        for det in ("SE2","InLens"):
            E=stack_norm(dog_energy(spec.stack(120,det,HS),sdog)); 
            for wum in (5,10): out["dog %s win%dum"%(det,wum)]=pick_peak(np.log(np.stack(agg_uniform(E,wum/spec.px))+1e-6),HS)
        Es={d:stack_norm(dog_energy(spec.stack(120,d,HS),sdog)) for d in ("SE2","InLens")}
        out["dog fused(stackwide) win5um"]=pick_peak(np.log(np.stack(agg_uniform([a+b for a,b in zip(Es["SE2"],Es["InLens"])],5/spec.px))+1e-6),HS)
        if "orient" in which:
            for det in ("SE2",):
                for (Lum,Wum) in ((4.3,0.6),(4.3,0.9)): out["dog %s oriented L%.1f W%.1f"%(det,Lum,Wum)]=pick_peak(np.log(np.stack(oriented(Es[det],th,coh,Lum/spec.px,Wum/spec.px,iso_sigma=1.6/spec.px))+1e-6),HS)
            out["dog fused oriented L4.3 W0.9"]=pick_peak(np.log(np.stack(oriented([a+b for a,b in zip(Es["SE2"],Es["InLens"])],th,coh,4.3/spec.px,0.9/spec.px,iso_sigma=1.6/spec.px))+1e-6),HS)
        out["_dogE"]=Es
    if "dual" in which:
        for sn in scheds:
            hset=SCHED[sn]; C={d:dual_cost(spec,d,hset) for d in ("SE2","InLens")}; Cn={d:C[d]/C[d].mean() for d in C}; fused=Cn["SE2"]+Cn["InLens"]
            for dn,Cv in (("SE2",Cn["SE2"]),("InLens",Cn["InLens"]),("fused",fused)):
                for an,fn in (("gauss1.2um",lambda V:[G(v,1.2/spec.px) for v in V]),("oriented",lambda V:oriented(list(V),th,coh,2.7/spec.px,0.6/spec.px,iso_sigma=1.2/spec.px))):
                    if dn!="SE2" and sn not in ("A(-30,30,90)",): continue
                    out["dual %s %s %s"%(sn,dn,an)]=pick_peak(np.stack(fn(Cv)),ZG,"min")
            del C,Cn,fused
    return out
if __name__=="__main__":
    import sys; task,seed=sys.argv[1],int(sys.argv[2]); spec=Spec(task,seed); t0=time.time(); out=run(spec); near=out.pop("_near"); out.pop("_dogE",None)
    print("%s seed %d px %.3f um  hstd %.1f um  near-boundary area %.2f  (%.0fs)"%(task,seed,spec.px,spec.hrel.std(),near.mean(),time.time()-t0))
    res={}
    for k,v in out.items(): m=evaluate(v,spec,near); m["abs_rmse"]=abs_err(v,spec); res[k]=m; print("%-44s RMS %.2f corr %.3f near %.2f away %.2f frac_near %.2f | abs WD err %.1f"%(k,m["rms"],m["corr"],m["rms_near"],m["rms_away"],m["frac_near"],m["abs_rmse"]),flush=True)
    np.savez_compressed("classic_%s_seed%d.npz"%(task,seed),**{k:v.astype(np.float32) for k,v in out.items()}); json.dump(res,open("classic_%s_seed%d.json"%(task,seed),"w"),indent=1)
