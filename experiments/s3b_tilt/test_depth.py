import sys, time, numpy as np
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent)); sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from cams import load_series
from mvs import prep, depth_map, neighbours, region_points
from mlm3.sem import view_to_region
D = Path(__file__).parent / "data/S3-b_seed3"
meta, cams, imgs = load_series(D)
tr = np.load(D / "truth_height_um_VALIDATION_ONLY.npz")
pre = [prep(im) for im in imgs]
name = sys.argv[1] if len(sys.argv) > 1 else "t00_r000"
i = [c.name for c in cams].index(name)
nbr = neighbours(cams, i)
print(name, "neighbours", [cams[j].name for j in nbr])
zs = np.arange(-0.5, 9.5, 0.1)
t0 = time.time()
z, conf, sc = depth_map(cams, pre, i, zs, nbr)
print("%.1f s" % (time.time() - t0))
fr = meta["frames"][i]
P = view_to_region(tr[name].astype(float), fr["pixel_um"], (fr["stage_x_mm"], fr["stage_y_mm"]), fr["tilt_deg"], fr["rot_deg"], meta["pivot_mm"], meta["roi_um"], fr["image_angle_deg"])
zt = P[..., 2]
err = np.abs(z - zt)
for thr in (0.1, 0.15, 0.3):
    print("fraction |dz| < %.2f um: %.3f" % (thr, np.mean(err < thr)))
good = conf > 0.5
print("conf>0.5: %.2f of pixels, of which within 0.15um: %.3f" % (good.mean(), np.mean(err[good] < 0.15)))
np.savez(D / ("depth_" + name + ".npz"), z=z, conf=conf, zt=zt)
import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
fig, ax = plt.subplots(1, 4, figsize=(20, 4))
ax[0].imshow(imgs[i], cmap="gray"); ax[1].imshow(z, vmin=0, vmax=9); ax[2].imshow(zt, vmin=0, vmax=9); ax[3].imshow(conf, vmin=0, vmax=1)
for a, t in zip(ax, ("image", "estimated z", "true z", "confidence")): a.set_title(t); a.axis("off")
plt.tight_layout(); plt.savefig("depth_" + name + ".png", dpi=60)
