"""Probe S3: timing per view, and the score ceiling from true heights of a few views (practice seed only)."""
import sys, time, os
from pathlib import Path
import numpy as np
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
os.environ.setdefault("EDMORE", str(ROOT.parent / "EDMORE"))
from mlm3.sem import open_session, grab, last_truth, set_kv, image_angle_deg, view_to_region
from mlm3.sem.score import score_s3, S3_TASKS

TASK = sys.argv[1] if len(sys.argv) > 1 else "S3-a"
s = open_session(TASK, 3, prefer="harness")
twin = s.twin
T = S3_TASKS[TASK]
FIELD_UM = 1.3 * T["roi_um"]
set_kv(twin, 5.0); twin.Set("DP_IMAGE_STORE", "512 * 384")
twin.Set("AP_MAG", 1003.4e-3 / (FIELD_UM * 1e-6)); twin.Execute("CMD_SCANRATE5")
PX = twin.Get("AP_PIXEL_SIZE", 0)[1] * 1e6
ANGLE = image_angle_deg(twin)
print(TASK, "pixel nm", PX * 1e3, "angle", ANGLE, "roi", s.roi_um)
pts = []
for tilt, rot in ((0, 0), (30, 0), (60, 0), (45, 90)):
    t0 = time.time()
    s.goto_region(tilt, rot)
    img = grab(twin)
    L = last_truth(twin, ("height_nm", "world_nm"))
    st = L["stage"]
    P = view_to_region(L["height_nm"] * 1e-3, PX, (st["x"] * 1e3, st["y"] * 1e3), tilt, rot, s.pivot_mm(), s.roi_um, ANGLE)
    pts.append(P.reshape(-1, 3))
    print("view", tilt, rot, "wall %.1fs" % (time.time() - t0), "clock %.0f" % s.clock_s)
from sem_twin import scene3d
scene3d.save_ply(str(Path(__file__).parent / "ceiling.ply"), np.concatenate(pts))
r = score_s3(s, str(Path(__file__).parent / "ceiling.ply"))
print({k: (round(v, 3) if isinstance(v, float) else v) for k, v in r.items()})
