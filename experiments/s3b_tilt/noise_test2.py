import sys, os, time, numpy as np, cv2
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent)); sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault("EDMORE", str(Path(__file__).resolve().parents[2] / "EDMORE"))
from mlm3.sem import open_session, grab, last_truth, set_kv, image_angle_deg, view_to_region
from mlm3.sem.score import S3_TASKS
from mvs import prep
from cams import Cam
s = open_session("S3-b", 3, prefer="harness"); twin = s.twin
T = S3_TASKS["S3-b"]; F = 1.3 * T["roi_um"]
set_kv(twin, 5.0); twin.Set("DP_IMAGE_STORE", "512 * 384"); twin.Set("AP_MAG", 1003.4e-3 / (F * 1e-6))
ANG = image_angle_deg(twin); CORR = 1.62e-6
meta = dict(roi_um=list(s.roi_um), pivot_mm=list(s.pivot_mm()))
def view(tilt, rot):
    s.goto_region(tilt, rot, wd_correction_m=CORR)
    im = grab(twin); L = last_truth(twin, ("height_nm", "clean"))
    px = float(twin.Get("AP_PIXEL_SIZE", 0)[1]) * 1e6
    _, x, y, z, t_, r_, m_ = twin.GetStagePosition()
    fr = dict(name="v", tilt_deg=tilt, rot_deg=rot, stage_x_mm=x * 1e3, stage_y_mm=y * 1e3, pixel_um=px, image_angle_deg=ANG)
    cam = Cam(fr, meta, im.shape)
    P = view_to_region(L["height_nm"] * 1e-3, px, (x * 1e3, y * 1e3), tilt, rot, s.pivot_mm(), s.roi_um, ANG)
    return im, np.asarray(L["clean"], np.float32), cam, P
def zn(a, b, win=7):
    k = (win, win)
    ma, mb = cv2.boxFilter(a, -1, k), cv2.boxFilter(b, -1, k)
    va, vb = cv2.boxFilter(a*a, -1, k) - ma*ma, cv2.boxFilter(b*b, -1, k) - mb*mb
    c = (cv2.boxFilter(a*b, -1, k) - ma*mb) / np.sqrt(np.maximum(va*vb, 1e-6))
    return c
for rate in (5, 8, 11):
    twin.Execute("CMD_SCANRATE%d" % rate)
    for (t1, r1) in ((15, 0), (15, 90), (30, 0)):
        im0, c0, cam0, P0 = view(0, 0)
        im1, c1, cam1, P1 = view(t1, r1)
        col, row, _ = cam1.project(P0)
        mp = (col.astype(np.float32), row.astype(np.float32))
        for tag, a, b in (("noisy", im0, im1), ("clean", c0, c1)):
            w = cv2.remap(prep(b), *mp, cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT, borderValue=0)
            c = zn(prep(a), w)
            print("rate %2d  0->%d/%d  %s: zncc at true surface mean %.3f median %.3f" % (rate, t1, r1, tag, c.mean(), np.median(c)), flush=True)
