import numpy as np, sys
from offline import load, available, rms_um, hfac
from silk_regions import reconstruct
task = sys.argv[1]; kw = dict(s1=2, s2=5) if task == "S2-d" else dict(s1=1, s2=2.5)
res = {}
for seed in available(task):
    d = load(task, seed); ht = d["h_true"]; h20 = d["a20_h"]
    seg = (d["a20"][[np.argmin(abs(h20 - 15)), np.argmin(abs(h20 - 50))]] if task == "S2-c" else d["a20"][(h20 >= -10) & (h20 <= 70)]).astype(np.float32).mean(0)
    st, hs = list(d["a120"][::3]), d["a120_h"][::3]
    line = []
    for t in (0, 512, 256, 160, 96):
        for mp in ((1500, 4000) if t else (0,)):
            if t and t * t < mp: continue
            h, info = reconstruct(st, hs, seg, tile=t, min_tile_px=mp, **kw)
            r = rms_um(h, ht); res.setdefault((t, mp), []).append(r); line.append(f"t{t}/{mp}: {r:.2f}")
    print(f"{task} seed {seed}: " + "  ".join(line), flush=True)
for k, v in res.items(): print(f"tile {k[0]} min {k[1]}: mean RMS {np.mean(v):.2f} um, height factor {hfac(np.mean(v)):.4f}")
