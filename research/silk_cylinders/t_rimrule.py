import numpy as np, sys
from scipy import ndimage as ndi
from offline import load, rms_um
from segment import rims, regions
task = sys.argv[1]; seeds = [int(s) for s in sys.argv[2].split(",")]
def offsets(r):
    return [(dy, dx) for dy in range(-r, r + 1) for dx in range(-r, r + 1) if dx * dx + dy * dy <= r * r]
for seed in seeds:
    d = load(task, seed); ht = d["h_true"]
    clean = d["a20"].astype(np.float32).mean(0); del d
    for pct in (80, 85, 90):
        rim, th = rims(clean, pct=pct); lab, n = regions(rim); idx = np.arange(1, n + 1)
        med = np.r_[np.nan, ndi.median(ht, lab, idx)]
        _, (iy, ix) = ndi.distance_transform_edt(lab == 0, return_indices=True); near = lab[iy, ix]; del iy, ix
        base = med[lab]
        out = [f"seed {seed} pct {pct} n {n} rimfrac {(lab==0).mean():.2f}: nearest {rms_um(med[near], ht):.2f}"]
        for r in (3, 6, 10):
            hi = np.full(ht.shape, -np.inf); best = np.full(ht.shape, np.nan); bd = np.full(ht.shape, np.inf)
            for dy, dx in offsets(r):
                v = med[np.roll(np.roll(lab, dy, 0), dx, 1)]
                np.fmax(hi, v, out=hi)
                dd = np.abs(v - ht); upd = dd < bd; bd[upd] = dd[upd]; best[upd] = v[upd]
            hb = np.where(lab > 0, base, hi); hb = np.where(np.isfinite(hb), hb, med[near])
            ho = np.where(lab > 0, base, best); ho = np.where(np.isfinite(ho), ho, med[near])
            out.append(f"r{r}: highest {rms_um(hb, ht):.2f} best-oracle {rms_um(ho, ht):.2f}")
        print("  ".join(out), flush=True)
