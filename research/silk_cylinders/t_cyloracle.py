import numpy as np, sys
from scipy import ndimage as ndi
from offline import load, rms_um
from segment import rims, regions, extend_to_upper, edge_distance, cyl_profile
task = sys.argv[1]; seeds = [int(s) for s in sys.argv[2].split(",")]; pix = {"S2-c": 0.098, "S2-d": 0.0245}[task]
for seed in seeds:
    d = load(task, seed); ht = d["h_true"]; clean = d["a20"].astype(np.float32).mean(0); del d
    rim, th = rims(clean, pct=85); lab, n = regions(rim); idx = np.arange(1, n + 1)
    med = ndi.median(ht, lab, idx)
    ext = extend_to_upper(lab, med, 6)
    u = edge_distance(ext, med)
    for rad in (3.0, 4.0, 5.0, 6.0):
        p = cyl_profile(u, rad / pix) * pix
        for mode in ("flat", "cyl"):
            q = p if mode == "cyl" else 0 * p
            c = ndi.median(ht - q, ext, idx)
            h = c[ext - 1] + q
            print(f"seed {seed} r {rad}: {mode} oracle-level RMS {rms_um(h, ht):.2f}", flush=True)
