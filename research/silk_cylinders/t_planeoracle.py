import numpy as np, sys
from scipy import ndimage as ndi
from offline import load, rms_um
from segment import rims, regions, robust_planes, eval_planes
task = sys.argv[1]; seeds = [int(s) for s in sys.argv[2].split(",")]
for seed in seeds:
    d = load(task, seed); ht = d["h_true"]; clean = d["a20"].astype(np.float32).mean(0); del d
    rim, th = rims(clean, pct=85); lab, n = regions(rim)
    coef, _, _ = robust_planes(lab, n, ht.astype(np.float32), iters=1, c=1e9)
    hp = eval_planes(lab, coef)
    core = lab > 0
    _, (iy, ix) = ndi.distance_transform_edt(lab == 0, return_indices=True); near = lab[iy, ix]
    hn = eval_planes(near, coef)
    e = (hp - ht)[core]; e -= e.mean()
    print(f"seed {seed}: oracle plane core {np.sqrt((e**2).mean()):.2f}  all(nearest) {rms_um(hn, ht):.2f}  | rim px error share:", end=" ")
    err = hn - ht; err -= err.mean(); tot = (err**2).sum(); print(f"{(err[~core]**2).sum()/tot:.2f}")
