import sys, time, numpy as np
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent)); sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from cams import load_series
from mvs import prep, depth_map, neighbours
from mlm3.sem import view_to_region
D = Path(__file__).parent / "data/S3-b_seed3"
meta, cams, imgs = load_series(D)
tr = np.load(D / "truth_height_um_VALIDATION_ONLY.npz")
name = "t00_r000"
i = [c.name for c in cams].index(name)
fr = meta["frames"][i]
P = view_to_region(tr[name].astype(float), fr["pixel_um"], (fr["stage_x_mm"], fr["stage_y_mm"]), fr["tilt_deg"], fr["rot_deg"], meta["pivot_mm"], meta["roi_um"], fr["image_angle_deg"])
zt = P[..., 2]
zs = np.arange(-0.5, 9.5, 0.1)
ti = np.clip(np.round((zt - zs[0]) / 0.1).astype(int), 0, len(zs) - 1)
for sigma in (6, 12, 30):
  for win in (7, 15):
    for nb_ in (["t15_r000"], ["t15_r000", "t15_r090", "t15_r180", "t15_r270"], None):
        nbr = [[c.name for c in cams].index(n) for n in nb_] if nb_ else neighbours(cams, i)
        pre = [prep(im, sigma) for im in imgs]
        z, conf, sc = depth_map(cams, pre, i, zs, nbr, win=win, top=1.0 if len(nbr) < 5 else 0.5)
        at_true = np.take_along_axis(sc, ti[None], 0)[0]
        ok = np.abs(z - zt) < 0.15
        print("sigma %2d win %2d nbr %d | zncc at true z: mean %.3f, median %.3f | best-z mean %.3f | argmax ok %.3f" % (sigma, win, len(nbr), at_true.mean(), np.median(at_true), conf.mean(), ok.mean()), flush=True)
