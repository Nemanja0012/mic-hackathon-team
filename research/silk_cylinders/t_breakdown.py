import numpy as np, sys
from scipy import ndimage as ndi
from offline import load, available
from silk_regions import reconstruct
from segment import rims, regions
task = sys.argv[1]
for seed in available(task):
    d = load(task, seed); ht = d["h_true"]; mat = d["material"]; h20 = d["a20_h"]
    seg = d["a20"][[np.argmin(abs(h20 - 15)), np.argmin(abs(h20 - 50))]].astype(np.float32).mean(0)
    st, hs = list(d["a120"][::3]), d["a120_h"][::3]
    h, info = reconstruct(st, hs, seg, **({"s1": 2, "s2": 5} if task == "S2-d" else {}))
    e = h - ht; e -= e.mean(); tot = (e ** 2).sum()
    rim, _ = rims(seg); core = ~ndi.binary_dilation(rim, iterations=2)
    tape = mat == 1 if (mat == 1).mean() < 0.5 else mat == 0
    parts = {"tape": tape, "rim band": ~core & ~tape, "fibre core": core & ~tape}
    print(f"{task} seed {seed}: RMS {np.sqrt((e**2).mean()):.2f} um | " + "  ".join(
        f"{k}: {m.mean()*100:.0f}% of px, {(e[m]**2).sum()/tot*100:.0f}% of error, RMS {np.sqrt((e[m]**2).mean()):.1f}" for k, m in parts.items()), flush=True)
