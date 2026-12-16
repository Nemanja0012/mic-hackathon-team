"""Offline ablation. Keep SE2+InLens pixel sources and correct only height."""
from pathlib import Path
import json,csv,sys
import numpy as np
from PIL import Image
from shutil import copyfile
root=Path(__file__).resolve().parents[1]/'silk-BSD'
out=[]
for suffix in 'cd':
    d=root/f'S2-{suffix}_{int(sys.argv[1])}'
    log=json.loads((d/'run.json').read_text())
    scores=log['scores']
    a,b=scores['SE2_IL'],scores['SE2_IL_BSD']
    wd=np.load(d/'SE2_IL_wd.npy')
    img=np.asarray(Image.open(d/'SE2_IL_aif.png'))
    verified=np.zeros(wd.shape,bool)
    for rec in log['records']:
        if rec['detector']=='SE2':
            verified|=(wd==np.float32(rec['wd_mm'])) & (img==np.asarray(Image.open(d/rec['file'])))
    assert verified.all()
    target=d/'separate'
    target.mkdir(exist_ok=True)
    for src,dst in [('SE2_IL_wd.npy','focus_wd_mm.npy'),('SE2_IL_aif.png','all_in_focus.png'),('SE2_IL_BSD_height.npy','height_um.npy')]:
        copyfile(d/src,target/dst)
    score=a['in_focus_fraction']/(1+b['height_rms_nm']/100)/(1+b['time_s']/600)
    out.append(dict(task=log['task'],focus_pct=a['in_focus_fraction']*100,rms_um=b['height_rms_nm']/1000,assumed_s=b['time_s'],estimated_score=score))
    print(out[-1])
with (root/'offline.csv').open('w',newline='') as f:
    w=csv.DictWriter(f,fieldnames=out[0].keys())
    w.writeheader()
    w.writerows(out)
