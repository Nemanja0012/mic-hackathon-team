import numpy as np, sys
from scipy import ndimage as ndi
from offline import load, rms_um
from segment import rims, regions, band_to_upper
task = sys.argv[1]; seeds = [int(s) for s in sys.argv[2].split(",")]
for seed in seeds:
    d = load(task, seed); ht = d["h_true"]; clean = d["a20"].astype(np.float32).mean(0); del d
    for pct in (80, 85):
        rim, th = rims(clean, pct=pct); lab, n = regions(rim); idx = np.arange(1, n + 1)
        med = ndi.median(ht, lab, idx)
        res = []
        for w in (8, 12, 16, 20, 26):
            ext = band_to_upper(lab, med, rmax=int(w), width=w)
            c = ndi.median(ht, ext, idx); h = c[ext - 1]
            res.append(f"w{w}: {rms_um(h, ht):.2f}")
        print(f"seed {seed} pct {pct}: " + "  ".join(res), flush=True)
