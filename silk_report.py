"""Export measured runs, a ZIP per selected stack, and a diagnostic figure."""
import csv
import json
from pathlib import Path
from zipfile import ZipFile
import numpy as np
from PIL import Image
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

root=Path(__file__).resolve().parent.parent/"silk-results"
rows=[]
for file in sorted(root.glob("*/score.json")):
    d=file.parent
    if not (d/"height_um.npy").exists(): continue
    log=json.loads(file.read_text())
    score=log["score"]
    meta=json.loads((d/"meta.json").read_text())
    probes=log["stack"]+[log["final"]]
    assert all(i["mag"]==meta["mag"] and abs(i["pixel_nm"]-meta["pixel_nm"])<.01 for i in probes)
    wds=[i["wd_mm"] for i in log["stack"]]
    assert np.allclose(np.diff(wds),np.diff(wds)[0])
    rows.append(dict(task=meta["task"],seed=meta["seed"],frames=len(wds),
                     step_um=round((wds[1]-wds[0])*1e3,4),span_um=round((wds[-1]-wds[0])*1e3,4),
                     start_mm=round(wds[0],7),end_mm=round(wds[-1],7),window_px=log.get("window_px",21),
                     focus_pct=round(score["in_focus_fraction"]*100,3),rms_um=round(score["height_rms_nm"]/1000,4),
                     clock_s=round(score["time_s"],2),score=round(score["score"],8),folder=d.name))
rows.sort(key=lambda r:(r["seed"],r["task"],-r["score"]))
with (root/"results.csv").open("w",newline="") as f:
    writer=csv.DictWriter(f,fieldnames=list(rows[0]))
    writer.writeheader()
    writer.writerows(rows)
for row in rows:
    print(row["folder"],row["focus_pct"],row["rms_um"],row["score"])
for seed in sorted(set(r["seed"] for r in rows)):
    pair=[next((r for r in rows if r["task"]==task and r["seed"]==seed and r["span_um"]==60
                and (r["frames"],r["window_px"])=={"S2-c":(5,61),"S2-d":(11,121)}[task]
                and r["folder"].endswith("_s8" if task=="S2-c" else "_s0")),None) for task in ["S2-c","S2-d"]]
    if not all(pair): continue
    fig,axes=plt.subplots(2,4,figsize=(15.6,7.6),layout="constrained")
    fig.suptitle(f"Silk paper   /   GeminiSEM   /   practice seed {seed}   /   60 µm WD span",fontsize=17,weight="bold")
    for j,r in enumerate(pair):
        d=root/r["folder"]
        meta=json.loads((d/"meta.json").read_text())
        files=[e["file"] for e in meta["frames"]]
        wd=np.load(d/"focus_wd_mm.npy")
        h=np.load(d/"height_um.npy")
        img=np.asarray(Image.open(d/"all_in_focus.png"))
        true=-np.load(d/"truth_wd_m.npy").astype(float)*1e6
        true-=true.min()
        h=h.astype(float)+np.mean(true-h)
        low=true<3
        err=(h-true)**2
        print(d.name, "Bottom <3 um: area %, squared error %, RMS elsewhere (um)",
              round(low.mean()*100,2),round(err[low].sum()/err.sum()*100,2),round(np.sqrt(err[~low].mean()),2))
        assert abs(np.std(h-true)-r["rms_um"])<.001
        check=np.zeros_like(img,dtype=bool)
        for e in meta["frames"]:
            select=wd==np.float32(e["wd_mm"])
            check |= select & (img==np.asarray(Image.open(d/e["file"])))
        assert check.all()
        with ZipFile(root/f'{r["task"]}_seed{seed}.zip',"w") as z:
            for name in ["meta.json"]+files: z.write(d/name,name)
        for i,(data,title,cmap,lo,hi) in enumerate([
                (img,"InLens fusion","gray",0,255),
                (h,"Estimated height","viridis",0,75),
                (true,"Reference height","viridis",0,75),
                (h-true,"Height error","RdBu_r",-30,30)]):
            ax=axes[j,i]
            im=ax.imshow(data,cmap=cmap,vmin=lo,vmax=hi,interpolation="antialiased")
            ax.set_xticks([]); ax.set_yticks([])
            if j==0: ax.set_title(title,fontsize=14)
            if i==0: ax.set_ylabel(f'{r["task"]}   /   {r["frames"]} frames\n{r["step_um"]:g} µm step',fontsize=12)
            if i in (2,3): fig.colorbar(im,ax=ax,shrink=.65,label="µm",extend="both" if i==3 else "neither")
            ax.set_xlabel([f'{r["focus_pct"]:.1f}% in focus',f'Focus window {r["window_px"]} px',f'Field {meta["pixel_nm"]*2.048:.1f} µm wide',f'RMS {r["rms_um"]:.2f} µm'][i],fontsize=11)
    fig.savefig(root/f"comparison_{seed}.png",dpi=120)
    plt.close(fig)
