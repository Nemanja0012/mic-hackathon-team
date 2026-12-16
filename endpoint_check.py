"""Check endpoints, recompute errors, and isolate the effect of each exposure."""
from pathlib import Path
import csv,json,sys
import numpy as np
from PIL import Image
from scipy.ndimage import gaussian_filter
from silk_slopes import refine
from tempfile import TemporaryDirectory
root=Path(__file__).resolve().parents[1]/'silk-endpoints'
methods=['SE2','SE2_IL','SE2_IL_BSD']

def audit(d):
    info=json.loads((d/'run.json').read_text())
    rr=info['records']
    n=5 if info['task']=='S2-c' else 11
    assert len(rr)==n+10
    assert [r['detector'] for r in rr]==['SE2']*n+['InLens']*2+['aBSD']*8
    assert [r['segment'] for r in rr[-8:]]==list('ABCDABCD')
    assert len(set((r['pixel_nm'],r['mag']) for r in rr))==1
    wds=[r['wd_mm'] for r in rr[:n]]
    assert np.allclose(np.diff(wds)*1000,60/(n-1))
    assert [r['wd_mm'] for r in rr[n:]]==[wds[0],wds[-1]]+[wds[0]]*4+[wds[-1]]*4
    assert np.array_equal(np.load(d/'SE2_IL_wd.npy'),np.load(d/'SE2_IL_BSD_wd.npy'))
    assert (d/'SE2_IL_aif.png').read_bytes()==(d/'SE2_IL_BSD_aif.png').read_bytes()
    frames=[np.asarray(Image.open(d/r['file'])) for r in rr]
    assert all(f.shape==(1536,2048) for f in frames)
    ref=-np.load(d/'reference_wd_m.npy').astype(float)*1e6
    prev=root.parent/'silk-BSD'/d.name
    if prev.exists():
        assert np.array_equal(np.load(prev/'reference_wd_m.npy'),np.load(d/'reference_wd_m.npy'))
        print(d.name,'same SE2 pixels as original',sum(np.array_equal(f,np.asarray(Image.open(prev/r['file']))) for f,r in zip(frames[:n],rr[:n])),n)
    results=[]
    names=['SE2','SE2 + 2 InLens','SE2 + 2 InLens + 8 aBSD']
    for name,key,size in zip(names,methods,[n,n+2,n+10]):
        h=np.load(d/(key+'_height.npy'))
        img=np.asarray(Image.open(d/(key+'_aif.png')))
        wd=np.load(d/(key+'_wd.npy'))
        ok=np.zeros(wd.shape,bool)
        for z,f in zip(wds,frames):
            ok|=(wd==np.float32(z))&(img==f)
        assert ok.all() and np.isfinite(h).all()
        sc=info['scores'][key]
        rms=float(np.std(h-ref))
        assert abs(rms-sc['height_rms_nm']*.001)<1e-4
        results.append(dict(task=info['task'],seed=info['seed'],method=name,n=size,
                            rms_um=rms,focus_pct=100*sc['in_focus_fraction'],score=sc['score'],time_s=sc['time_s']))
    # Fixed two-InLens mask, one quadrant set at a time. These are offline RMS comparisons only.
    def mask(f):
        return np.rint(gaussian_filter(f.astype(np.float32),2))<=89
    near,far=frames[n:n+2]
    combined=mask((near.astype(np.float32)+far)*.5)
    se=np.load(d/'SE2_height.npy')
    base=np.where(combined,0.,se)
    assert np.array_equal(base,np.load(d/'SE2_IL_height.npy'))
    a=base/60.
    weight=a*a/(a*a+(1-a)**2)
    lens=weight*near+(1-weight)*far
    controls=dict(task=info['task'],seed=info['seed'])
    for tag,f,group in [('min',near,frames[-8:-4]),('max',far,frames[-4:])]:
        controls['one_InLens_'+tag]=np.std(np.where(mask(f),0.,se)-ref)
        with TemporaryDirectory(dir=root) as scratch:
            hh,_=refine(base,lens,combined,np.stack(group),info['angle'],rr[0]['pixel_nm']*.001,Path(scratch))
        controls['one_BSD_set_'+tag]=np.std(hh-ref)
    controls['two_InLens']=results[1]['rms_um']
    controls['two_BSD_sets']=results[2]['rms_um']
    print(controls,flush=True)
    (d/'checked.json').write_text(json.dumps([results,controls],indent=2))
    return results,controls

if __name__=='__main__':
    metrics=[];variants=[]
    for seed in sys.argv[1:]:
        for task in ['S2-c','S2-d']:
            d=root/f'{task}_{seed}'
            if not (d/'reference_wd_m.npy').exists(): continue
            res,v=audit(d) if not (d/'checked.json').exists() else json.loads((d/'checked.json').read_text())
            metrics.extend(res);variants.append(v)
    for name,rows in [('metrics',metrics),('controls',variants)]:
        if rows:
            with (root/(name+'.csv')).open('w',newline='') as f:
                writer=csv.DictWriter(f,fieldnames=list(rows[0]))
                writer.writeheader()
                writer.writerows(rows)
