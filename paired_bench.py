"""Matched timed comparison of Petar's team configuration and the latest endpoint variant."""
import json,sys
from pathlib import Path
import numpy as np
from PIL import Image
from silk_multidetector import static_view_cache, silk, stacks, Session, score_s2, edmore, image_angle_deg
from reconstruction.s2 import reconstruct
from scipy.ndimage import gaussian_filter
from silk_slopes import refine
root=Path(__file__).resolve().parents[1]/'silk-paired'

def run(task,seed,method):
    d=root/f'{task}_{seed}'/method
    d.mkdir(exist_ok=True,parents=True)
    if any(d.iterdir()): raise FileExistsError(d)
    s=Session(task,seed,backend='edmore',port=8482)
    print('Start',task,seed,method,flush=True)
    t=s.twin
    stage=t.GetStagePosition()
    records=[]
    def grab(w,det,seg=None):
        if seg: silk.write(t,'DP_ABSD_SEGMENT',seg)
        f,rec=silk.grab(s,w,det)
        if seg: assert silk.read(t,'DP_ABSD_SEGMENT')==seg
        assert stage==t.GetStagePosition()
        records.append(dict(rec,detector=det,segment=seg))
        print(len(records),det,seg,round(w,6),flush=True)
        return f
    if method=='Petar':
        # Same final control acquisition as in acquisition.run_s2.run(petar_stack=True).
        r,meta,frames,report=silk.run(s,0,detector='InLens')
        records=report['stack']
        control=report['final']
        h,wd,img=r['height_um'],r['focus_wd_mm'],r['image']
        ws=[e['wd_mm'] for e in records]
    else:
        n,win,shift=(5,61,8) if task=='S2-c' else (11,121,0)
        w0=silk.setup(s,'SE2')
        ws=silk.silk_wds_mm(w0,n,shift)
        frames=[grab(w,'SE2') for w in ws]
        r=reconstruct(frames,{'frames':records},{'window_px':win})
        silk.write(t,'DP_DETECTOR_TYPE','InLens')
        near,far=[grab(w,'InLens') for w in (ws[0],ws[-1])]
        mask=np.rint(gaussian_filter(far.astype(np.float32),2))<=89
        a=r['height_um']/60
        w=a*a/(a*a+(1-a)**2)
        lens=near*w+far*(1-w)
        wd=np.where(mask,np.float32(ws[-1]),r['focus_wd_mm'])
        img=np.where(mask,frames[-1],r['image'])
        silk.write(t,'DP_DETECTOR_TYPE','aBSD')
        q=[np.stack([grab(z,'aBSD',seg) for seg in 'ABCD']) for z in (ws[0],ws[-1])]
        bsd=q[0]*w+q[1]*(1-w)
        h,_=refine(np.where(mask,0.,r['height_um']),lens,mask,bsd,image_angle_deg(t),records[0]['pixel_nm']/1000,d)
        silk.write(t,'DP_DETECTOR_TYPE','SE2')
        grab(float(np.median(wd)),'SE2')
        control=records.pop()
    sc=score_s2(s,h,wd)
    print(task,seed,method,sc,flush=True)
    ok=np.zeros(img.shape,bool)
    for f,z in zip(frames,ws): ok|=(wd==np.float32(z))&(img==f)
    assert ok.all()
    truth=s.last_truth(['wd_true_m'])['wd_true_m']
    assert np.array_equal(truth,np.load(root.parent/'silk-endpoints'/d.parent.name/'reference_wd_m.npy'))
    np.save(d/'height.npy',h)
    np.save(d/'wd.npy',wd)
    Image.fromarray(img).save(d/'aif.png')
    (d/'result.json').write_text(json.dumps(dict(score=sc,records=records,control=control,stage=stage,seed=seed,method=method),indent=2))
    t.ClosingControl()

if __name__=='__main__':
    edmore.setup()
    from sem_twin.instrument import GeminiSemTwin
    from sem_twin.server import ApiServer
    from sem_twin.__main__ import load_settings
    cfg=load_settings()
    twin=GeminiSemTwin('geminisem_500',seed=20261117,start_beam_on=True,column_model=cfg['column_model'],time_scale=cfg['startup']['time_scale'])
    static_view_cache()
    server=ApiServer(twin,'127.0.0.1',8482)
    server.start()
    try:
        for seed in (17,23):
            for task in ('S2-c','S2-d'):
                for name in (('Petar','Current') if seed==17 else ('Current','Petar')):
                    if not (root/f'{task}_{seed}'/name/'result.json').exists(): run(task,seed,name)
    finally:
        server.stop()
