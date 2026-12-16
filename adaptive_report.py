"""Validate exported pixels and compare against practice truth after acquisition."""
import sys,json,csv
from pathlib import Path
import numpy as np
from PIL import Image
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

root=Path(__file__).resolve().parents[1]/'adaptive-results'

def report(seed):
    chosen={}
    for folder in ('final','tuned'):
        if folder=='tuned' and '--baseline' in sys.argv:
            continue
        for path in (root/folder).glob(f'S2-*_{seed}/result.json'):
            chosen[path.parent.name]=path
    paths=[chosen[k] for k in sorted(chosen)]
    if not paths:
        raise ValueError(f'No completed acquisitions for seed {seed}')
    tag=str(seed)+('_baseline' if '--baseline' in sys.argv else '')
    fig,axes=plt.subplots(len(paths),4,figsize=(16,len(paths)*3.55),squeeze=False,layout='constrained')
    rows=[]
    for row,path in zip(axes,paths):
        d=path.parent
        m=json.loads(path.read_text())
        sc=m['score']
        z=np.array(m['z_um'])
        wd=np.load(d/'wd_mm.npy')
        img=np.asarray(Image.open(d/'aif.png'))
        ok=np.zeros_like(img,bool)
        # Tuning frames and scouts taken before a stigmator change cannot
        # supply pixels for the final image.
        records=m['records']
        if d.parent.name=='tuned' and any(m['stig']):
            records=records[21:]
        for r in records:
            if r['detector']==m['source'] and '_tune' not in r['file']:
                ok|=(wd==np.float32(r['wd_mm']))&(img==np.asarray(Image.open(d/r['file'])))
        assert ok.all()
        ref=-np.load(d/'reference_wd_m.npy').astype(float)*1e6
        ref-=ref.min()
        h=np.load(d/'height_um.npy')
        h=h+np.mean(ref-h)
        rms=np.std(h-ref)
        before=np.std(np.load(d/'focus_height_um.npy')-ref)
        assert abs(rms-sc['height_rms_nm']/1000)<.001
        task=m['task']
        if d.parent.name=='tuned':
            previous=root/'final'/d.name/'reference_wd_m.npy'
            if previous.exists():
                assert np.array_equal(np.load(d/'reference_wd_m.npy'),np.load(previous))
        if (root.parent/'silk-endpoints'/d.name/'reference_wd_m.npy').exists():
            assert np.array_equal(np.load(d/'reference_wd_m.npy'),np.load(root.parent/'silk-endpoints'/d.name/'reference_wd_m.npy'))
        values=dict(task=task,seed=seed,frames=len(m['records']),pairs=len(z),min_wd_mm=m['wd0_mm']-z[-1]*.001,
                    max_wd_mm=m['wd0_mm']-z[0]*.001,step_um=z[1]-z[0],focus_pct=sc['in_focus_fraction']*100,
                    dual_rms_um=before,bsd_rms_um=rms,score=sc['score'],time_s=sc['time_s'])
        print(task,*[round(x,5) for x in list(values.values())[2:]])
        # Robust extrema of the acquired focal planes actually used for AIF.
        values['lower_focus_wd_mm'],values['upper_focus_wd_mm']=np.percentile(wd,[99,.3])
        values['source']=m['source']
        values['bsd_wd_mm_low'],values['bsd_wd_mm_high']=sorted(m['wd0_mm']-np.array(m['bsd_z_um'])/1000)
        rows.append(values)
        lim=ref.max()
        err=max(.1,np.percentile(abs(h-ref),97))
        for ax,x,title,cmap,vmin,vmax in zip(row,[img,h,ref,h-ref],
            [f"{task}   {m['source']}   {values['focus_pct']:.1f}% in focus",'Height + BSD (µm)','Twin reference (µm)',f'Error (µm)   RMS {rms:.3f}'],
            ['gray','viridis','viridis','RdBu_r'],[0,0,0,-err],[255,lim,lim,err]):
            im=ax.imshow(x,cmap=cmap,vmin=vmin,vmax=vmax)
            ax.set_title(title)
            ax.axis('off')
            if cmap!='gray': fig.colorbar(im,ax=ax,shrink=.74)
    fig.savefig(root/f'panel_{tag}.png',dpi=160)
    with (root/f'metrics_{tag}.csv').open('w',newline='') as f:
        writer=csv.DictWriter(f,fieldnames=rows[0])
        writer.writeheader()
        writer.writerows(rows)

if __name__=='__main__': report(int(sys.argv[1]))
