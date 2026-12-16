import sys, os, time, numpy as np, cv2
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent)); sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault("EDMORE", str(Path(__file__).resolve().parents[2] / "EDMORE"))
from mlm3.sem import open_session, grab, last_truth, set_kv, image_angle_deg, view_to_region
from mlm3.sem.score import S3_TASKS
from mvs import prep, zncc_stack
s = open_session("S3-b", 3, prefer="harness"); twin = s.twin
T = S3_TASKS["S3-b"]; F = 1.3 * T["roi_um"]
set_kv(twin, 5.0); twin.Set("DP_IMAGE_STORE", "512 * 384"); twin.Set("AP_MAG", 1003.4e-3 / (F * 1e-6))
ANG = image_angle_deg(twin)
CORR = 1.62e-6
for rate in (5, 7, 9, 11):
    twin.Execute("CMD_SCANRATE%d" % rate)
    ft = float(twin.Get("AP_FRAME_TIME", 0)[1]) / 1e3
    px = float(twin.Get("AP_PIXEL_SIZE", 0)[1]) * 1e6
    res = []
    for tilt in (0, 15):
        s.goto_region(tilt, 0, wd_correction_m=CORR)
        im = grab(twin); L = last_truth(twin, ("height_nm", "clean"))
        st = L["stage"]
        P = view_to_region(L["height_nm"] * 1e-3, px, (st["x"] * 1e3, st["y"] * 1e3), tilt, 0, s.pivot_mm(), s.roi_um, ANG)
        res.append((im, L["clean"], P))
    (i0, c0, P0), (i1, c1, P1) = res
    # warp view 1 onto view 0 by the true correspondence: use true points of view 0 projected into view 1 via cams
    from cams import Cam
    import json
    def cam_for(tilt):
        _, x, y, z, t_, r_, m_ = twin.GetStagePosition()
        return None
    print("rate %2d frame time %.1f s, pixel %.1f nm; noise std of im0 vs clean (grey) %.1f, signal std %.1f" % (rate, ft, px * 1e3, np.std(i0.astype(float) - c0 * (i0.mean() / max(c0.mean(), 1e-9))), np.std(i0)), flush=True)
