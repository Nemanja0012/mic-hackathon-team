"""Validate the cameras against the practice truth: view_to_region of the true heights must project back to its pixels."""
import sys, os
from pathlib import Path
import numpy as np
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(Path(__file__).parent))
os.environ.setdefault("EDMORE", str(ROOT.parent / "EDMORE"))
from cams import load_series
from mlm3.sem import view_to_region

D = Path(__file__).parent / "data" / "S3-b_seed3"
meta, cams, imgs = load_series(D)
tr = np.load(D / "truth_height_um_VALIDATION_ONLY.npz")
print("image shape", imgs[0].shape)
for c, fr in list(zip(cams, meta["frames"]))[::3]:
    h = tr[c.name].astype(float)                       # um, height towards the gun relative to the pivot
    P = view_to_region(h, fr["pixel_um"], (fr["stage_x_mm"], fr["stage_y_mm"]), fr["tilt_deg"], fr["rot_deg"],
                       meta["pivot_mm"], meta["roi_um"], fr["image_angle_deg"])
    col, row, dep = c.project(P)
    H, W = h.shape
    cc, rr = np.meshgrid(np.arange(W), np.arange(H))
    e = np.hypot(col - cc, row - rr)
    print(c.name, "median pixel error %.4f, max %.4f; depth error median %.4f um" % (np.median(e), e.max(), np.median(np.abs(dep - h))))
