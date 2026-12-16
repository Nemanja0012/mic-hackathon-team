"""Offline variant: max WD for the substrate, both endpoints to guide integration."""
from endpoint_check import root,sys,np,Image,gaussian_filter,refine,json,csv

def replay(d):
    m=json.loads((d/'run.json').read_text())
    dest=d/'max_mask'
    dest.mkdir(exist_ok=True)
    if (dest/'audit.json').exists():
        return json.loads((dest/'audit.json').read_text())
    raw=lambda name:np.asarray(Image.open(d/name))
    base=np.load(d/'SE2_height.npy')
    near,far=[raw(f'InLens_{x}.png') for x in ('min','max')]
    mask=np.rint(gaussian_filter(far.astype(np.float32),2))<=89
    a=base/60
    w=a*a/(a*a+(1-a)**2)
    lens=near*w+far*(1-w)
    bsd=np.stack([raw(k+'_min.png')*w+raw(k+'_max.png')*(1-w) for k in 'ABCD'])
    h,details=refine(np.where(mask,0.,base),lens,mask,bsd,m['angle'],m['records'][0]['pixel_nm']/1000,dest)
    np.save(dest/'height_um.npy',h)
    # Use max-WD SE2 pixels on the estimated substrate. All other pixels come from unmodified SE2 focus selection.
    last=m['records'][-11]
    assert last['detector']=='SE2'
    img=np.where(mask,raw(last['file']),raw('SE2_aif.png'))
    Image.fromarray(img).save(dest/'all_in_focus.png')
    wd=np.where(mask,np.float32(last['wd_mm']),np.load(d/'SE2_wd.npy'))
    np.save(dest/'focus_wd_mm.npy',wd)
    ref=-np.load(d/'reference_wd_m.npy').astype(float)*1e6
    result=dict(task=m['task'],seed=m['seed'],mean_mask_rms_um=m['scores']['SE2_IL_BSD']['height_rms_nm']/1000,max_mask_rms_um=np.std(h-ref))
    (dest/'audit.json').write_text(json.dumps(result,indent=2))
    return result

if __name__=='__main__':
    rows=[]
    for d in sorted(root.glob('S2-*')):
        if (d/'reference_wd_m.npy').exists():
            rows.append(replay(d))
            print(rows[-1],flush=True)
    with (root/'max_mask.csv').open('w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=rows[0].keys())
        w.writeheader()
        w.writerows(rows)
