"""Practice acquisition for S2 on an unseen paper field, using the local EDMORE twin."""
from pathlib import Path
import sys, json
import numpy as np
from PIL import Image
from acquisition import silk, stacks
from reconstruction.s2 import reconstruct
sem,tasks=stacks._mlm3()
from mlm3 import edmore
from mlm3.sem.api import Session, image_angle_deg
from mlm3.sem.score import score_s2
from scipy.ndimage import gaussian_filter

root=Path(__file__).resolve().parents[1]/"silk-BSD"

def static_view_cache():
    # One immutable field in this private process. Recompute the four segment
    # electronics, defocus, scan and shot noise for every exposure.
    from sem_twin import scene3d
    render,signals=scene3d.render_gbuffer,scene3d.signals
    state={}
    def view(v):
        key=tuple((k,x.tobytes() if isinstance(x,np.ndarray) else x) for k,x in vars(v).items())
        if state.get('key')!=key:
            state.clear()
            state.update(key=key,gb=render(v))
        return state['gb']
    def yields(gb,kv,px,A):
        key=(kv,px,A.tobytes())
        if gb is not state.get('gb'):
            return signals(gb,kv,px,A)
        if state.get('signal_key')!=key:
            state.update(signal_key=key,signals=signals(gb,kv,px,A))
        return state['signals']
    scene3d.render_gbuffer=view
    scene3d.signals=yields

def take(task,seed):
    s=Session(task,seed,backend='edmore',port=8471)
    t=s.twin
    count,win,shift=(5,61,8) if task=='S2-c' else (11,121,0)
    d=root/f'{task}_{seed}'
    d.mkdir(exist_ok=False,parents=True)
    w0=silk.setup(s,'SE2')
    wds=silk.silk_wds_mm(w0,count,shift)
    stage=t.GetStagePosition()
    assert stage[0]==0
    info=dict(task=task,seed=seed,window_px=win,angle=image_angle_deg(t),wd0_mm=w0*1000,
              stage_mm=list(np.array(stage[1:4])*1000),kv=tasks[task]['eht_kv'],aperture_um=20,
              records=[],scores={})
    def log():
        (d/'run.json').write_text(json.dumps(info,indent=2))
    def shot(wd,det,filename,seg=None):
        if seg: silk.write(t,'DP_ABSD_SEGMENT',seg)
        f,rec=silk.grab(s,wd,det)
        if seg: assert silk.read(t,'DP_ABSD_SEGMENT')==seg
        assert stage==t.GetStagePosition()
        rec.update(file=filename,detector=det,segment=seg)
        info['records'].append(rec)
        Image.fromarray(f).save(d/filename,compress_level=1)
        log()
        print(task,filename,rec['wd_mm'],np.percentile(f,[1,50,99]),flush=True)
        return f
    frames=np.stack([shot(w,'SE2',f'SE2_{i:02}.png') for i,w in enumerate(wds)])
    def evaluate(name,h):
        src=np.clip(np.rint((h/1000+wds[0]-wds[-1])/(wds[0]-wds[1])),0,len(wds)-1).astype(int)
        wd=wds[src].astype(np.float32)
        sc=score_s2(s,h,wd)
        info['scores'][name]=sc
        print(name,sc,flush=True)
        np.save(d/(name+'_height.npy'),h)
        np.save(d/(name+'_wd.npy'),wd)
        Image.fromarray(np.take_along_axis(frames,src[None],0)[0]).save(d/(name+'_aif.png'))
        log()
    r=reconstruct(frames,{'frames':info['records']},{'window_px':win})
    h=r['height_um']
    evaluate('SE2',h)
    silk.write(t,'DP_DETECTOR_TYPE','InLens')
    lens=shot(wds[-1],'InLens','InLens.png')
    mask=np.rint(gaussian_filter(lens.astype(np.float32),2))<=89
    base=np.where(mask,0.,h)
    evaluate('SE2_IL',base)
    silk.write(t,'DP_DETECTOR_TYPE','aBSD')
    focus=float(np.median(r['focus_wd_mm']))
    bsd=np.stack([shot(focus,'aBSD',seg+'.png',seg) for seg in 'ABCD'])
    from silk_slopes import refine
    est,details=refine(base,lens,mask,bsd,info['angle'],info['records'][0]['pixel_nm']/1000,d)
    info.update(details)
    evaluate('SE2_IL_BSD',est)
    truth=s.last_truth(['wd_true_m'])
    np.save(d/'reference_wd_m.npy',truth['wd_true_m'])
    s.twin.ClosingControl()

if __name__=='__main__':
    edmore.setup()
    from sem_twin.instrument import GeminiSemTwin
    from sem_twin.server import ApiServer
    from sem_twin.__main__ import load_settings
    cfg=load_settings()
    twin=GeminiSemTwin("geminisem_500",seed=20261117,start_beam_on=True,
                       column_model=cfg['column_model'],time_scale=cfg['startup']['time_scale'])
    static_view_cache()
    server=ApiServer(twin,'127.0.0.1',8471)
    server.start()
    try:
        for task in sys.argv[2:]:
            take(task,int(sys.argv[1]))
    finally:
        server.stop()
