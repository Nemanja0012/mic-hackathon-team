import numpy as np, time, sys
from offline import load, rms_um, hfac
from recon import focus_volume, dff, up
task = sys.argv[1]; seeds = [int(s) for s in sys.argv[2].split(",")]
for seed in seeds:
    d = load(task, seed)
    print(seed, "alpha", d["meta"]["a120_alpha"], d["meta"]["a20_alpha"], "d50 a120", np.round(np.array(d["meta"]["a120_d50"])*1e9))
    for name in ("a120", "a20"):
        for (s1, s2, win, ds) in ((1, 3, 7, 2), (1, 3, 15, 2), (1, 3, 31, 2), (0.7, 2, 15, 1)):
            t0 = time.time()
            F = focus_volume(d[name], s1, s2, win, ds)
            h, c = dff(F, d[name + "_h"])
            H = up(h, ds, d["h_true"].shape)
            r = rms_um(H, d["h_true"])
            print(f"  {name} s1 {s1} s2 {s2} win {win} ds {ds}: RMS {r:.2f} um  hfac {hfac(r):.4f}  {time.time()-t0:.1f}s")
