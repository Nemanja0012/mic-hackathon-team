import sys, time, numpy as np
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent)); sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from cams import load_series
from mvs import prep, depth_map, neighbours, sgm
from mlm3.sem import view_to_region
import os
D = Path(__file__).parent / "data" / os.environ.get("DATA", "S3-b_seed3")
MAXANG = float(os.environ.get("MAXANG", "35"))
meta, cams, imgs = load_series(D)
tr = np.load(D / "truth_height_um_VALIDATION_ONLY.npz")
pre = [prep(im) for im in imgs]
name = sys.argv[1] if len(sys.argv) > 1 else "t00_r000"
win = int(sys.argv[2]) if len(sys.argv) > 2 else 9
i = [c.name for c in cams].index(name)
nbr = neighbours(cams, i, max_angle=MAXANG)
zs = np.arange(-0.5, 9.5, 0.1)
t0 = time.time()
z, conf, sc = depth_map(cams, pre, i, zs, nbr, win=win)
print("sweep %.1f s" % (time.time() - t0))
fr = meta["frames"][i]
P = view_to_region(tr[name].astype(float), fr["pixel_um"], (fr["stage_x_mm"], fr["stage_y_mm"]), fr["tilt_deg"], fr["rot_deg"], meta["pivot_mm"], meta["roi_um"], fr["image_angle_deg"])
zt = P[..., 2]
def rep(tag, z):
    err = np.abs(z - zt)
    print(tag, " ".join("<%.2f: %.3f" % (t, np.mean(err < t)) for t in (0.1, 0.15, 0.3)))
rep("argmax ", z)
for P1, P2 in ((0.08, 0.8), (0.15, 1.5), (0.25, 3.0), (0.4, 6.0)):
    t0 = time.time()
    k, S = sgm(sc, imgs[i], P1, P2)
    print("SGM %.1f s" % (time.time() - t0), end=" ")
    rep("P1=%.2f P2=%.2f" % (P1, P2), zs[0] + k * (zs[1] - zs[0]))
    zk = zs[0] + k * (zs[1] - zs[0])
import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
fig, ax = plt.subplots(1, 3, figsize=(15, 4))
ax[0].imshow(zk, vmin=0, vmax=9); ax[1].imshow(zt, vmin=0, vmax=9); ax[2].imshow(np.clip(np.abs(zk - zt), 0, 1)); 
for a, t in zip(ax, ("SGM z", "true z", "|error| (um, clipped 1)")): a.set_title(t); a.axis("off")
plt.tight_layout(); plt.savefig("sgm_" + name + ".png", dpi=60)
