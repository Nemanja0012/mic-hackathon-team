"""Geometry check of tilt views (truth, development only): fit pixel = A (x, y, z) + b for every view from its own
world positions, then predict where the 0-degree pixels land in a tilted view. Compares with the analytic model
(parallax = -z sin T along the image direction of the stage y axis, cos T foreshortening)."""
import json
import sys
import numpy as np

task, seed = sys.argv[1], int(sys.argv[2])
D = "/home/tanacko/Documents/Doktorat/Hakaton/data/tilt"
d = np.load(f"{D}/{task}_s{seed}.npz"); meta = json.load(open(f"{D}/{task}_s{seed}.json"))
print("angle", meta["angle"], {k: v for k, v in meta.items() if k.startswith("move_cost")})
H, W = d["t0_sr2_world"].shape[:2]
v, u = np.mgrid[0:H:8, 0:W:8]
W0 = d["t0_sr2_world"][::8, ::8].reshape(-1, 3).astype(np.float64).mean(0)
for key in [k for k in d.files if k.endswith("_world") and "-" not in k and "sr2" in k]:
    w = d[key][::8, ::8].reshape(-1, 3).astype(np.float64); w = w - W0
    A = np.c_[w, np.ones(len(w))]
    cu = np.linalg.lstsq(A, u.ravel(), rcond=None)[0]; cv = np.linalg.lstsq(A, v.ravel(), rcond=None)[0]
    res = np.hypot(A @ cu - u.ravel(), A @ cv - v.ravel())
    print(f"{key:18s} u = {np.round(cu[:3]*1e3, 4)} /um  v = {np.round(cv[:3]*1e3, 4)} /um   resid px: median {np.median(res):.3f} p99 {np.percentile(res,99):.3f}")
