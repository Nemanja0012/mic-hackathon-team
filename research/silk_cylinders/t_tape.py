import numpy as np, sys
from offline import load, available, rms_um, hfac
from silk_regions import reconstruct
task = sys.argv[1]; kw = {"s1": 2, "s2": 5} if task == "S2-d" else {}
a, b = [], []
for seed in available(task):
    d = load(task, seed); ht = d["h_true"]; h20 = d["a20_h"]
    seg = (d["a20"][[np.argmin(abs(h20 - 15)), np.argmin(abs(h20 - 50))]] if task == "S2-c" else d["a20"][(h20 >= -10) & (h20 <= 70)]).astype(np.float32).mean(0)
    st, hs = list(d["a120"][::3]), d["a120_h"][::3]
    h0, _ = reconstruct(st, hs, seg, tape=False, **kw); h1, info = reconstruct(st, hs, seg, tape=True, **kw)
    a.append(rms_um(h0, ht)); b.append(rms_um(h1, ht))
    print(f"{task} seed {seed}: without shared tape {a[-1]:.2f} um, with {b[-1]:.2f} um  (tape regions {info.get('tape_regions', 0)})", flush=True)
print(f"mean: {np.mean(a):.2f} -> {np.mean(b):.2f} um; height factor {hfac(np.mean(a)):.4f} -> {hfac(np.mean(b)):.4f}")
