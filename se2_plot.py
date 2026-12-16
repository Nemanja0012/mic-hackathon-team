"""Scientific comparison panels and synchronized viewer, using unmodified stack files."""
from pathlib import Path
import os
import json
from se2_compare import get_pair, root
import numpy as np
from PIL import Image
os.environ.setdefault("MPLCONFIGDIR",str(root/".mpl"))
import matplotlib
matplotlib.use("Agg")
from matplotlib import pyplot as plt

dataset=[]
for d in sorted(root.glob("S2-*_edmore_*"),key=lambda x:x.name[5]+x.name[3]):
    if not (d/"score.json").exists(): continue
    folders,m,logs,t=get_pair(d)
    labels=[]
    for log in logs:
        s=log['score']
        labels.append(f"{s['in_focus_fraction']*100:.1f}% в фокусе  ·  RMS {s['height_rms_nm']/1000:.2f} мкм")
    width=m['pixel_nm']*2048/1000
    bar=20 if width>100 else 5
    dataset.append(dict(name=f"{m['task']}  ·  seed {m['seed']}",frames=m['frames'],bar=bar,width=width,
        setup=f"InLens / SE2   ·   {m['kv']:g} кВ   ·   {m['mag']:.0f}×   ·   поле {width:.1f} мкм   ·   {m['pixel_nm']:.2f} нм/пикс.   ·   апертура 20 мкм",
        path=[x.relative_to(root.parent).as_posix() for x in folders],labels=labels))
    def panel(ax,f,bar=bar,width=width):
        ax.imshow(np.asarray(Image.open(f)),cmap='gray',vmin=0,vmax=255)
        ax.axis("off")
        ax.plot([80,80+2048*bar/width],[1430,1430],color="white",lw=3)
        ax.text(80,1360,f'{bar} мкм',color="white",fontsize=10,bbox=dict(facecolor="black",alpha=.65,edgecolor='none',pad=2))
    if m['task']=="S2-c":
        fig,axs=plt.subplots(2,2,figsize=(11,9.4),layout="constrained")
        fig.suptitle(f"Шёлковая бумага   /   Исходные кадры   /   seed {m['seed']}",fontsize=17,weight='bold')
        for a,z in zip(axs[0],['InLens','SE2']): a.set_title(z,fontsize=15)
    j=0 if m['task']=="S2-c" else 1
    middle=m['frames'][len(m['frames'])//2]
    for i,f in enumerate(folders):
        panel(axs[j,i],f/middle['file'])
        axs[j,i].text(.03,.95,f"{m['task']}   ·   {m['kv']:g} кВ   ·   WD {middle['wd_mm']:.6f} мм",color="white",
                      transform=axs[j,i].transAxes,va='top',bbox=dict(facecolor="black",alpha=.68,pad=4,edgecolor='none'))
    if j==1:
        fig.savefig(root/f"raw_{m['seed']}.png",dpi=135)
        plt.close(fig)
    fig2,ax=plt.subplots(2,3,figsize=(14,7.8),layout="constrained")
    fig2.suptitle(f"{m['task']}   /   seed {m['seed']}   /   поле {width:.1f} мкм   /   {len(m['frames'])} кадров",fontsize=16)
    for i,f in enumerate(folders):
        panel(ax[i,0],f/'all_in_focus.png')
        h=np.load(f/'height_um.npy').astype(float)
        h+=np.mean(t-h)
        label=('InLens','SE2')[i]
        ax[i,0].set_title(f"{label}   ·   {labels[i].split('  ·')[0]}")
        for col,q,cm,lo,hi,title in [(1,h,'viridis',0,75,'Высота, мкм'),(2,h-t,'RdBu_r',-30,30,'Ошибка, мкм   ·   '+labels[i].split('·  ')[1])]:
            a=ax[i,col]
            im=a.imshow(q,cmap=cm,vmin=lo,vmax=hi)
            a.set_title(title)
            a.axis("off")
            fig2.colorbar(im,ax=a,shrink=.78,extend='both')
    fig2.savefig(root/f"{m['task']}_{m['seed']}.png",dpi=115)
    plt.close(fig2)
template=Path(__file__).with_name('paired.html').read_text(encoding="utf8")
(root/'viewer.html').write_text(template.replace('__DATA__',json.dumps(dataset,ensure_ascii=False)).replace("im.src=a.path","im.src='../'+a.path"),encoding='utf8')
print(len(dataset),'pairs')

# Compare height maps after removing the global offset as in score_s2.
if len(dataset)==4:
    from zipfile import ZipFile
    fig,axs=plt.subplots(4,4,figsize=(16,13.7),layout="constrained")
    fig.suptitle("Шёлковая бумага   /   Высота, мкм   /   Ошибка RMS под каждой картой",fontsize=18)
    for j,title in enumerate(["InLens","SE2","SE2 + 1 кадр InLens","Эталон двойника"]):
        axs[0,j].set_title(title,fontsize=15)
    with ZipFile(root/'paired_viewer.zip','w') as archive:
        archive.write(root/'viewer.html','silk-SE2/viewer.html')
        for i,a in enumerate(dataset):
            x,y=[root.parent/path for path in a['path']]
            for path in (x,y):
                for name in ['meta.json','all_in_focus.png']+[q['file'] for q in a['frames']]:
                    archive.write(path/name,(path/name).relative_to(root.parent).as_posix())
            t=np.load(y/'truth_wd_m.npy').astype(float)
            t=(t.max()-t)*1e6
            for j,h in enumerate([np.load(x/'height_um.npy'),np.load(y/'height_um.npy'),np.load(y/'hybrid_height_um.npy'),t]):
                ax=axs[i,j]
                hh=h+np.mean(t-h)
                im=ax.imshow(hh,cmap='viridis',vmin=0,vmax=75)
                ax.set_xticks([])
                ax.set_yticks([])
                if j==0: ax.set_ylabel(a['name'],fontsize=13)
                ax.set_xlabel(f'{np.std(h-t):.2f} мкм' if j<3 else f"Поле {a['width']:.1f} мкм",fontsize=12)
    fig.colorbar(im,ax=axs,shrink=.65,extend="both",label="Высота, мкм")
    fig.savefig(root/'heights.png',dpi=110)
    plt.close(fig)
