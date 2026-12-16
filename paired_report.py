"""Verify paired results and summarize with equal weight per field."""
from pathlib import Path
import csv, json, os
import numpy as np
root=Path(__file__).resolve().parents[1]/'silk-paired'
os.environ.setdefault('MPLCONFIGDIR',str(root/'.mpl'))
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
rows=[]
fields=[]
for task in ('S2-c','S2-d'):
    for seed in (17,23):
        d=root/f'{task}_{seed}'
        if not all((d/m/'result.json').exists() for m in ['Petar','Current']): continue
        ref=-np.load(root.parent/'silk-endpoints'/d.name/'reference_wd_m.npy').astype(float)*1e6
        ref-=ref.min()
        layers=[]
        for m in ['Petar','Current']:
            p=d/m
            meta=json.loads((p/'result.json').read_text())
            if m=='Petar': stage=meta['stage']
            assert meta['stage']==stage and meta['seed']==seed
            sc=meta['score']
            assert sc['task']==task and sc['aperture_um']==20
            shots=meta['records']
            assert len(shots)=={'S2-c':{'Petar':9,'Current':15},'S2-d':{'Petar':22,'Current':21}}[task][m]
            assert all(r['mag']==(5000 if task=='S2-c' else 20000) for r in shots+[meta['control']])
            z=np.load(p/'height.npy').astype(float)
            z+=np.mean(ref-z)
            layers.append(z)
            rms=np.std(z-ref)
            frac=sc['in_focus_fraction']
            assert np.isclose(rms,sc['height_rms_nm']/1000)
            assert np.isclose(sc['score'],frac/(1+rms*10)/(1+sc['time_s']/600))
            rows.append(dict(task=task,seed=seed,method=m,frames_with_control=len(shots)+1,
                  rms_um=rms,mae_um=np.mean(abs(z-ref)),focus_pct=frac*100,time_s=sc['time_s'],score=sc['score']))
        fields.append((d.name,layers+[ref]))
        print(d.name,[(round(r['rms_um'],3),round(r['focus_pct'],1),round(r['time_s'],2),round(r['score'],7)) for r in rows[-2:]])
if not rows: raise SystemExit('Waiting for paired fields')
with (root/'paired.csv').open('w',newline='') as f:
    w=csv.DictWriter(f,fieldnames=rows[0].keys())
    w.writeheader()
    w.writerows(rows)
for task in ('S2-c','S2-d','all'):
    part=[r for r in rows if r['task']==task or task=='all']
    if not part: continue
    print(task)
    for k in ('rms_um','mae_um','focus_pct','time_s','score'):
        a,b=[np.mean([r[k] for r in part if r['method']==name]) for name in ('Petar','Current')]
        print(k,'%.7f -> %.7f; delta %.3f; ratio %.4f' % (a,b,b-a,b/a))
if len(fields)==4:
    fig,axes=plt.subplots(4,3,figsize=(12,13.6),layout='constrained')
    fig.suptitle('Шёлковая бумага   /   Высота поверхности, мкм',fontsize=17,weight='bold')
    for ax,title in zip(axes[0],['Петар · InLens','SE2 + InLens + aBSD','Эталон двойника']):
        ax.set_title(title,fontsize=14)
    for i,(name,layers) in enumerate(fields):
        axes[i,0].set_ylabel(name.replace('_','   /   seed '),fontsize=12)
        for j,z in enumerate(layers):
            ax=axes[i,j]
            im=ax.imshow(z,cmap='viridis',vmin=0,vmax=80)
            ax.set_xticks([]);ax.set_yticks([])
            if j<2:
                r=rows[2*i+j]
                ax.set_xlabel(f"RMS {r['rms_um']:.2f} мкм    ·    в фокусе {r['focus_pct']:.1f}%")
            else: ax.set_xlabel('Поле 200,7 мкм' if 'S2-c' in name else 'Поле 50,2 мкм')
    fig.colorbar(im,ax=axes,shrink=.7,extend='both',label='мкм')
    fig.savefig(root/'paired.png',dpi=120)
