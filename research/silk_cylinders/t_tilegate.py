import numpy as np, sys
from offline import load, available, rms_um, hfac
from segment import rims, regions
import silk_regions as S
task = sys.argv[1]; s1, s2 = (2, 5) if task == "S2-d" else (1, 2.5)
res = {}
for seed in available(task):
    d = load(task, seed); ht = d["h_true"]; h20 = d["a20_h"]
    seg = (d["a20"][[np.argmin(abs(h20 - 15)), np.argmin(abs(h20 - 50))]] if task == "S2-c" else d["a20"][(h20 >= -10) & (h20 <= 70)]).astype(np.float32).mean(0)
    st, hs = list(d["a120"][::3]), d["a120_h"][::3]
    rim, _ = S.rims(seg); lab, n = S.regions(rim)
    lvR = S.peak_heights(S.region_energy(st, lab, n, s1, s2), hs)
    line = []
    for t in (256, 384):
        sub, m = S.split_tiles(lab, n, t, 4000)
        Et = S.region_energy(st, sub, m, s1, s2)
        lvT = S.peak_heights(Et, hs); conf = Et.max(0)
        # parent region of each tile piece
        parent = np.zeros(m + 1, int); parent[sub.ravel()] = lab.ravel(); parent = parent[1:]
        for thr in (1.5, 2.0, 3.0):
            for dmin in (6.0, 12.0):
                use = (conf >= thr) & (np.abs(lvT - lvR[parent - 1]) >= dmin)
                lv = np.where(use, lvT, lvR[parent - 1])
                h = lv[S.rim_to_upper(sub, lv) - 1]
                r = rms_um(h, ht); res.setdefault((t, thr, dmin), []).append(r)
                line.append(f"t{t} c{thr} d{dmin:.0f}: {r:.2f}")
    print(f"{task} seed {seed}: " + "  ".join(line), flush=True)
for k, v in sorted(res.items(), key=lambda kv: np.mean(kv[1])): print(f"tile {k[0]} conf {k[1]} dmin {k[2]}: mean RMS {np.mean(v):.2f}  per seed {np.round(v, 2)}")
