import numpy as np
from offline import load, available
from silk_regions import reconstruct
for seed in available("S2-d"):
    d = load("S2-d", seed); ht = d["h_true"]
    fr = d["a20"][(d["a20_h"] >= -10) & (d["a20_h"] <= 70)]
    h, _ = reconstruct(list(d["a120"][::3]), d["a120_h"][::3], fr.astype(np.float32).mean(0), s1=2, s2=5)
    e = h - ht; e -= np.median(e)
    print(f"seed {seed}: share with |height error| <= DOF:  " + "  ".join(f"+-{x} um {np.mean(np.abs(e) <= x):.2f}" for x in (3.7, 5.4, 12, 22)), flush=True)
