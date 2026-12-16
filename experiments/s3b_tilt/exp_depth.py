import sys, os, time, numpy as np, cv2
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent)); sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from cams import load_series
from mvs import depth_map, neighbours, sgm
from mlm3.sem import view_to_region
D = Path(__file__).parent / "data/S3-b_seed3_fine"
meta, cams, imgs = load_series(D)
tr = np.load(D / "truth_height_um_VALIDATION_ONLY.npz")
names = [c.name for c in cams]
def prep2(im, pre, sigma=12):
    f = im.astype(np.float32)
    if pre > 0: f = cv2.GaussianBlur(f, (0, 0), pre)
    lo = cv2.GaussianBlur(f, (0, 0), sigma); hp = f - lo
    sd = np.sqrt(cv2.GaussianBlur(hp * hp, (0, 0), sigma)) + 1.0
    return hp / sd
def truth_z(i):
    fr = meta["frames"][i]
    return view_to_region(tr[names[i]].astype(float), fr["pixel_um"], (fr["stage_x_mm"], fr["stage_y_mm"]), fr["tilt_deg"], fr["rot_deg"], meta["pivot_mm"], meta["roi_um"], fr["image_angle_deg"])[..., 2]
zs = np.arange(-0.5, 9.5, 0.1)
refs = sys.argv[1].split(",")
for pre in [float(x) for x in sys.argv[2].split(",")]:
  for win in [int(x) for x in sys.argv[3].split(",")]:
    P = [prep2(im, pre) for im in imgs]
    for name in refs:
        i = names.index(name); nbr = neighbours(cams, i, max_angle=float(sys.argv[4]) if len(sys.argv) > 4 else 30, max_n=8)
        z, conf, sc = depth_map(cams, P, i, zs, nbr, win=win)
        k, S = sgm(sc, imgs[i], 0.4, 6.0); zk = zs[0] + k * 0.1
        zt = truth_z(i); e = np.abs(zk - zt)
        print("pre %.1f win %2d %s (%d nbr): <0.1 %.3f <0.15 %.3f <0.3 %.3f" % (pre, win, name, len(nbr), (e < .1).mean(), (e < .15).mean(), (e < .3).mean()), flush=True)
