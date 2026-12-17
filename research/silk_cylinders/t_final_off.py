import numpy as np, sys, time
from offline import load, available, rms_um, hfac
from silk_regions import reconstruct
task = sys.argv[1]
res = {}
for seed in available(task):
    d = load(task, seed); ht = d["h_true"]; h20 = d["a20_h"]
    seg = d["a20"][[np.argmin(abs(h20 - 15)), np.argmin(abs(h20 - 50))]].astype(np.float32).mean(0)
    for step in (2, 3):     # every 2nd / 3rd frame of the 2 um stack: 4 / 6 um
        for r in (6, 9):
            h, _ = reconstruct(list(d["a120"][::step]), d["a120_h"][::step], seg, r=r)
            res.setdefault((step * 2, r), []).append(rms_um(h, ht))
    print(seed, {k: round(v[-1], 2) for k, v in res.items()}, flush=True)
for k, v in res.items():
    print(f"stack {k[0]} um, rim r {k[1]}: mean RMS {np.mean(v):.2f} um  -> height factor {hfac(np.mean(v)):.4f}")
