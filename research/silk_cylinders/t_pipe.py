"""End-to-end offline check on the dense train data: estimated heights (no truth used), several acquisition options."""
import numpy as np, sys, time
from offline import load, available, rms_um, hfac
from silk_regions import reconstruct
task = sys.argv[1]; seeds = [int(s) for s in sys.argv[2].split(",")] if len(sys.argv) > 2 else available(task)
rows = {}
for seed in seeds:
    d = load(task, seed); ht = d["h_true"]
    a120, h120, a20, h20 = d["a120"], d["a120_h"], d["a20"], d["a20_h"]; del d
    opts = {
        "seg=mean a20 (26 fr), stack 2um": (a20.astype(np.float32).mean(0), slice(None)),
        "seg=2 a20 frames, stack 2um": (a20[[np.argmin(abs(h20 - 15)), np.argmin(abs(h20 - 50))]].astype(np.float32).mean(0), slice(None)),
        "seg=2 a20 frames, stack 4um": (a20[[np.argmin(abs(h20 - 15)), np.argmin(abs(h20 - 50))]].astype(np.float32).mean(0), slice(None, None, 2)),
        "seg=mean a120, stack 4um": (a120[::2].astype(np.float32).mean(0), slice(None, None, 2)),
        "seg=2 a20 frames, stack 6um": (a20[[np.argmin(abs(h20 - 15)), np.argmin(abs(h20 - 50))]].astype(np.float32).mean(0), slice(None, None, 3)),
    }
    for name, (seg, sl) in opts.items():
        t0 = time.time()
        h, info = reconstruct(a120[sl], h120[sl], seg)
        r = rms_um(h, ht)
        rows.setdefault(name, []).append(r)
        print(f"seed {seed} {name}: RMS {r:.2f} um hfac {hfac(r):.4f} regions {info['n_regions']} ({time.time()-t0:.1f}s)", flush=True)
print("\nmean RMS over seeds:")
for k, v in rows.items():
    print(f"  {k}: {np.mean(v):.2f} um  (hfac of mean {hfac(np.mean(v)):.4f})")
