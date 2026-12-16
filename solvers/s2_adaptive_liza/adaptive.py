"""Adaptive S2 practice runner. Heights and relative focus coordinates in microns."""
import json
import sys
from pathlib import Path
import numpy as np
from PIL import Image
from silk_multidetector import (static_view_cache, silk, stacks, Session,
                                score_s2, edmore, image_angle_deg)
from silk_slopes import refine
import cv2

root=Path(__file__).resolve().parents[1]/'adaptive-results'
# Nominal DOF and relief from the challenge, plus local support in pixels.
settings={'S2-a':(4,9,25),'S2-b':(2,7,31),'S2-c':(33,70,21),'S2-d':(7,60,35)}

def energy(frame,win):
    x=frame.astype('f')
    dog=cv2.GaussianBlur(x,(0,0),1)-cv2.GaussianBlur(x,(0,0),2.5)
    return cv2.blur(dog*dog,(win,win))

def isotropic(frame,win):
    # The two astigmatic line foci can each give a spurious sharpness peak.
    # Use the smaller eigenvalue of the local gradient covariance.
    x=cv2.GaussianBlur(frame.astype('f'),(0,0),.8)
    dx=cv2.Sobel(x,-1,1,0)
    dy=cv2.Sobel(x,-1,0,1)
    a,b,c=[cv2.blur(v,(win,win)) for v in (dx*dx,dy*dy,dx*dy)]
    return np.maximum(a+b-np.hypot(a-b,2*c),0)

def centroid(curve):
    floor=curve.min(0)
    threshold=floor+.38*(curve.max(0)-floor)
    mass=np.zeros_like(floor)
    moment=np.zeros_like(floor)
    for i,c in enumerate(curve):
        w=np.maximum(c-threshold,0)
        mass+=w
        moment+=w*i
    return np.divide(moment,mass,out=np.full_like(moment,(len(curve)-1)/2),where=mass>0)

def plan(scout,planes,dof):
    """Bracket robust lower/upper surface peaks within a nominal scouting envelope.

    Bounds are proxies for the lowest and highest visible texture. A buried
    substrate cannot be observed. Preserve the envelope if evidence is weak.
    """
    # Reject flat curves and boundary maxima. Quantiles suppress isolated noise.
    if dof<=4:
        # The response of fine tin texture can have a broad plateau.
        center=centroid(scout)
        valid=(scout.max(0)>1.5*scout.min(0))
        if valid.mean()>.01:
            lo,hi=np.percentile(center[valid],[1,99.7])
            pad=1.55*dof/(planes[1]-planes[0])
            a=max(0,int(np.floor(lo-pad)))
            b=min(len(planes)-1,int(np.ceil(hi+pad)))
            stride=planes[1]-planes[0]
            subdivisions=int(np.ceil(stride/(.72*dof)))
            return np.linspace(planes[a],planes[b],(b-a)*subdivisions+1)
    idx=scout.argmax(0)
    peak=scout.max(0)
    good=(idx>0)&(idx<len(planes)-1)&(peak>1.12*np.median(scout,0))
    if good.mean()<.01:
        low,high=0,len(planes)-1
    else:
        low,high=np.percentile(idx[good],[1,99.7])
        low=max(0,int(np.floor(low))-1)
        high=min(len(planes)-1,int(np.ceil(high))+1)
    span=planes[high]-planes[low]
    n=int(np.clip(np.ceil(span/(.74*dof)),4,16))
    # Keep the scout grid when it provides appropriate spacing.
    if high-low>=2*n:
        return planes[low:high+1:2] if (high-low)%2==0 else np.linspace(planes[low],planes[high],n+1)
    if high-low>=n:
        return planes[low:high+1]
    return np.linspace(planes[low],planes[high],n+1)

def reconstruct(frames,z,win,paper):
    # Use one scale per detector, constant across the series.
    curve=None
    for stack in frames:
        measure=energy if paper else isotropic
        e=np.stack([measure(f,win) for f in stack])
        e/=max(float(np.median(e.max(0)[::8,::8])),1e-6)
        if curve is None: curve=e
        else: curve+=e
        del e
    k=curve.argmax(0).astype(np.int32)
    def at(i): return np.take_along_axis(curve,i[None],axis=0)[0]
    a,b,c=at(np.maximum(k-1,0)),at(k),at(np.minimum(k+1,len(z)-1))
    shift=.5*(c-a)/np.maximum(2*b-a-c,1e-6)
    shift[(k==0)|(k==len(z)-1)]=0
    h=(k.astype('f')+shift)*float(z[1]-z[0])
    if not paper:
        h=.75*h+.25*centroid(curve)*float(z[1]-z[0])
    h=cv2.GaussianBlur(h,(0,0),12 if paper else win/7)
    mask=np.zeros_like(k,bool)
    if paper:
        mask=cv2.GaussianBlur(frames[0][0],(0,0),2)<=89
        # A dark pore may have too little texture to resolve the substrate.
        interior=cv2.erode(mask.astype('uint8'),np.ones((11,11),'uint8')).astype(bool)
        floor=0
        if interior.sum()>500:
            response=np.array([energy(f,7)[interior].mean() for f in frames[1]])
            early=response[:max(2,len(z)//3)]
            if early.max()>1.1*np.median(response):
                floor=int(early.argmax())
        h[mask]=z[floor]-z[0]
    src=np.clip(np.rint(h/(z[1]-z[0])),0,len(z)-1).astype(int)
    def compose(stack):
        out=np.empty_like(stack[0])
        for i,f in enumerate(stack): np.copyto(out,f,where=src==i)
        return out
    lens=compose(frames[0])
    return h,mask,src,lens,compose(frames[1]) if paper else lens

def run(task,seed):
    d=root/('tuned' if task in ('S2-a','S2-b') else 'final')/f'{task}_{seed}'
    if (d/'result.json').exists():
        print('Reusing completed run',d)
        return
    d.mkdir(exist_ok=True,parents=True)
    s=Session(task,seed,backend='edmore',port=8501)
    t=s.twin
    stage=t.GetStagePosition()
    if abs(silk.read(t,'AP_APERTURESIZE')*1e6-20)>.1:
        silk.write(t,'DP_APERTURE',0)
    for axis in ('AP_STIG_X','AP_STIG_Y'):
        silk.write(t,axis,0.)
    for param in ('AP_BRIGHTNESS','AP_CONTRAST'):
        silk.write(t,param,46. if task=='S2-a' else 50.)
    w0=1000*stacks.setup_s2(s,detector='InLens',petar=True)
    dof,relief,win=settings[task]
    paper=task in ('S2-c','S2-d')
    records=[]
    cache={}
    def shot(det,x,seg=None):
        key=(det,round(float(x),6),seg,tuple(silk.read(t,k) for k in ('AP_STIG_X','AP_STIG_Y')))
        if key not in cache:
            silk.write(t,'DP_DETECTOR_TYPE',det)
            if seg: silk.write(t,'DP_ABSD_SEGMENT',seg)
            f,r=silk.grab(s,w0-x*.001,det)
            assert stage==t.GetStagePosition()
            if seg: assert silk.read(t,'DP_ABSD_SEGMENT')==seg
            filename=f'{len(records):02}_{det}{seg or ""}.png'
            records.append(dict(r,file=filename,detector=det,segment=seg))
            cache[key]=(f,r['wd_mm'])
            print(task,seed,filename,round(x,3),flush=True)
        return cache[key]
    pad=max(6,relief*.16)
    # Relative Z increases towards the column, so WD decreases.
    planes=np.linspace(-pad,relief+pad,9)
    measure=energy if paper else isotropic
    scout=np.stack([measure(shot('InLens',x)[0],win)[::16,::16] for x in planes])
    if task in ('S2-a','S2-b'):
        # Coordinate search at the strongest two-dimensional texture plane.
        # Do not mix pre-alignment scouts into the final focus curve.
        x=planes[np.argmax(np.median(scout,axis=(1,2)))]
        for step in (4.,1.5):
            for axis in ('AP_STIG_X','AP_STIG_Y'):
                center=silk.read(t,axis)
                trials=[]
                for value in (center-step,center,center+step):
                    silk.write(t,axis,float(value))
                    f,r=silk.grab(s,w0-x*.001,'InLens')
                    assert stage==t.GetStagePosition()
                    filename=f'{len(records):02}_tune.png'
                    records.append(dict(r,file=filename,detector='InLens',segment=None,
                                        stig=[silk.read(t,k) for k in ('AP_STIG_X','AP_STIG_Y')]))
                    cache[('tune',len(records))]=(f,r['wd_mm'])
                    quality=float(np.median(isotropic(f,win)[::8,::8]))
                    trials.append((quality,value))
                    print('Tune',axis,value,quality,flush=True)
                silk.write(t,axis,float(max(trials)[1]))
    z=plan(scout,planes,dof)
    stacks2=[[shot(det,x) for x in z] for det in ('InLens','SE2')]
    frames=[[p[0] for p in stack] for stack in stacks2]
    h,mask,src,lens,img=reconstruct(frames,z,win,paper)
    wd=np.array([p[1] for p in stacks2[int(paper)]],dtype='f')[src]
    span=float(z[-1]-z[0])
    bsd_z=z[[len(z)//4,-1-len(z)//4]]
    q=[np.stack([shot('aBSD',x,seg)[0] for seg in 'ABCD']) for x in bsd_z]
    w=np.clip((h+z[0]-bsd_z[0])/np.ptp(bsd_z),0,1).astype('f')
    bsd=q[0]*(1-w)+q[1]*w
    final,details=refine(h,lens,mask,bsd,image_angle_deg(t),records[0]['pixel_nm']/1000,d,span,min(2,dof*.1))
    final[mask]=h[mask]
    sc=score_s2(s,final,wd)
    print(task,seed,sc,flush=True)
    # Practice-only validation begins here. The estimates are already scored.
    truth=s.last_truth(['wd_true_m'])['wd_true_m']
    np.save(d/'reference_wd_m.npy',truth)
    np.save(d/'height_um.npy',final)
    np.save(d/'focus_height_um.npy',h)
    np.save(d/'wd_mm.npy',wd)
    Image.fromarray(img).save(d/'aif.png')
    for r,(f,_) in zip(records,cache.values()): Image.fromarray(f).save(d/r['file'],compress_level=1)
    info=dict(stig=[silk.read(t,k) for k in ("AP_STIG_X","AP_STIG_Y")],score=sc,task=task,seed=seed,records=records,wd0_mm=w0,z_um=z.tolist(),
              bsd_z_um=bsd_z.tolist(),source='SE2' if paper else 'InLens',**details)
    (d/'result.json').write_text(json.dumps(info,indent=2))
    t.ClosingControl()

if __name__=='__main__':
    edmore.setup()
    from sem_twin.instrument import GeminiSemTwin
    from sem_twin.server import ApiServer
    from sem_twin.__main__ import load_settings
    cfg=load_settings()
    twin=GeminiSemTwin('geminisem_500',seed=20261117,start_beam_on=True,column_model=cfg['column_model'],time_scale=cfg['startup']['time_scale'])
    static_view_cache()
    server=ApiServer(twin,'127.0.0.1',8501)
    server.start()
    try:
        for task in (sys.argv[2:] or ['S2-a','S2-b','S2-c','S2-d']): run(task,int(sys.argv[1]))
    finally:
        server.stop()
