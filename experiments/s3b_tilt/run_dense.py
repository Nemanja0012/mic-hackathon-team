"""Depth maps for every view (plane sweep + SGM), stored per view. usage: python run_dense.py DATA_FOLDER [max_angle]"""
import sys, os, time
from pathlib import Path
import numpy as np

sys.path.insert(0, str(Path(__file__).parent))
from cams import load_series
from mvs import prep, depth_map, neighbours, sgm

DATA = Path(__file__).parent / "data" / (sys.argv[1] if len(sys.argv) > 1 else "S3-b_seed3_fine")
MAXANG = float(sys.argv[2]) if len(sys.argv) > 2 else 30.0
ZMIN, ZMAX, DZ = -0.5, 9.5, 0.1
meta, cams, imgs = load_series(DATA)
pre = [prep(im) for im in imgs]
zs = np.arange(ZMIN, ZMAX + 1e-9, DZ)
out = DATA / "depth"
out.mkdir(exist_ok=True)
t0 = time.time()
for i, c in enumerate(cams):
    nbr = neighbours(cams, i, max_angle=MAXANG, max_n=8)
    if len(nbr) < 2:
        print(c.name, "too few neighbours, skipped"); continue
    z, conf, sc = depth_map(cams, pre, i, zs, nbr, win=9)
    k, S = sgm(sc, imgs[i], 0.4, 6.0)
    zk = zs[0] + k.astype(np.float32) * DZ
    # sub-step refinement on the aggregated cost
    a = np.take_along_axis(S, np.clip(k - 1, 0, len(zs) - 1)[None], 0)[0]
    b = np.take_along_axis(S, k[None], 0)[0]
    c_ = np.take_along_axis(S, np.clip(k + 1, 0, len(zs) - 1)[None], 0)[0]
    den = a - 2 * b + c_
    off = np.where(den > 1e-6, 0.5 * (a - c_) / np.maximum(den, 1e-6), 0.0)
    off = np.clip(off, -1, 1) * ((k > 0) & (k < len(zs) - 1))
    zk = zk + off.astype(np.float32) * DZ
    sim = np.take_along_axis(sc, k[None], 0)[0]           # photometric similarity at the chosen depth
    np.savez_compressed(out / (c.name + ".npz"), z=zk.astype(np.float32), sim=sim.astype(np.float32), nbr=np.array(nbr))
    print("%s  %d neighbours  mean sim %.2f  %.0f s" % (c.name, len(nbr), sim.mean(), time.time() - t0), flush=True)
