import numpy as np, sys, time
from offline import load, rms_um, hfac
from silk_regions import reconstruct
seed = int(sys.argv[1])
d = load("S2-d", seed); ht = d["h_true"]; print("a20 heights", d["a20_h"], "shift", d["meta"].get("a120_shift"), d["meta"].get("a20_shift"))
for segname, seg in (("mean all a20", d["a20"].astype(np.float32).mean(0)), ("mean a120", d["a120"].astype(np.float32).mean(0))):
    for step in (1, 2, 3):
        for (s1, s2) in ((1.0, 2.5), (2.0, 5.0)):
            for pct in (85,):
                t0 = time.time()
                h, info = reconstruct(list(d["a120"][::step]), d["a120_h"][::step], seg, s1=s1, s2=s2, pct=pct)
                r = rms_um(h, ht)
                print(f"{segname} stack {2*step}um bp {s1},{s2}: RMS {r:.2f} hfac {hfac(r):.4f} n {info['n_regions']} {time.time()-t0:.1f}s", flush=True)
