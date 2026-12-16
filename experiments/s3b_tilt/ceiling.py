import sys, os, numpy as np
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent)); sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from cams import load_series
from mlm3.sem import view_to_region
D = Path(__file__).parent / "data/S3-b_seed3_fine"
meta, cams, imgs = load_series(D)
tr = np.load(D / "truth_height_um_VALIDATION_ONLY.npz")
pts = []
for i, c in enumerate(cams):
    fr = meta["frames"][i]
    P = view_to_region(tr[c.name].astype(float), fr["pixel_um"], (fr["stage_x_mm"], fr["stage_y_mm"]), fr["tilt_deg"], fr["rot_deg"], meta["pivot_mm"], meta["roi_um"], fr["image_angle_deg"])
    pts.append(P.reshape(-1, 3))
P = np.concatenate(pts)
P = P[(np.abs(P[:, 0]) < 12.6) & (np.abs(P[:, 1]) < 12.6)]
key = np.floor(P / 0.05).astype(np.int64); _, idx = np.unique(key, axis=0, return_index=True); P = P[idx]
np.save("ceiling28.npy", P)
from mlm3 import edmore; edmore.setup()
from sem_twin import scene3d
scene3d.save_ply("ceiling28.ply", P)
print(len(P))
