"""Challenge 3.23, S2-c / S2-d (silk paper): fibre-region depth from focus. SmartSEM calls only, classical.

Acquisition
  1. 120 um aperture (larger than 20 um is allowed), fastest scan: a focus stack over the paper's relief. The large
     aperture makes the depth of field short, so focus tells height.
  2. 20 um aperture: a few image frames spread over the relief (each covers +-DOF at the task's target); the last of
     them is the scored task frame. The delivered image and each pixel's reported WD come from these frames.
Reconstruction (silk_regions.py)
  rims cut the field into fibre patches, focus summed per patch gives its height, rim pixels go to the upper fibre.
"""
import os
import sys
import time

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

from mlm3.sem import grab                                   # noqa: E402
from mlm3.sem.score import S2_TASKS                          # noqa: E402
import silk_regions                                          # noqa: E402

APS = [20, 7, 10, 15, 30, 60, 120]                          # DP_APERTURE index -> um
P = {
    # stack heights (um above the start WD) for the 120 um aperture, image frame heights at 20 um
    "S2-c": dict(stack=np.arange(-16.0, 76.01, 6.0), image=np.array([2.0, 30.0, 58.0]), image_sr=2, bp=(1.0, 2.5)),
    "S2-d": dict(stack=np.arange(-16.0, 76.01, 6.0), image=np.arange(-10.0, 70.01, 6.0), image_sr=0, bp=(2.0, 5.0)),
}


def _set_wd(t, wd_m):
    t.Set("AP_WD", float(wd_m))


def solve_s2(session, params=None):
    task = session.task
    if task not in P:
        raise ValueError("silk solver: S2-c and S2-d only")
    p = dict(P[task], **(params or {}))
    t = session.twin
    T = S2_TASKS[task]
    t.Set("DP_IMAGE_STORE", "2048 * 1536"); t.Set("AP_MAG", T["mag"])
    w0 = float(t.Get("AP_WD", 0)[1])

    # 1. large-aperture focus stack
    t.Set("DP_APERTURE", APS.index(120)); t.Execute("CMD_SCANRATE0")
    hs = np.asarray(p["stack"], float)
    stack = []
    for h in hs:
        _set_wd(t, w0 - h * 1e-6)
        stack.append(grab(t))
    # 2. image frames at 20 um (the last one is the scored task frame)
    t.Set("DP_APERTURE", APS.index(20)); t.Execute("CMD_SCANRATE%d" % int(p["image_sr"]))
    if p.get("iprobe_A"):
        # lower probe current: the condenser gets stronger, the convergence angle smaller, the depth of field longer
        t.Set("AP_IPROBE", float(p["iprobe_A"]))
    if p.get("auto_stig"):
        # correct the hidden astigmatism (SmartSEM auto function), focused on the middle of the relief
        _set_wd(t, w0 - float(np.median(p["image"])) * 1e-6)
        t.Execute("CMD_AUTO_STIG")
        t0 = time.time()
        while time.time() - t0 < 120 and str(t.Get("DP_AUTO_FN_STATUS", 0)[1]).lower() not in ("idle", "0", "done", "off"):
            time.sleep(0.2)
    ims, wds = [], []
    for h in p["image"]:
        _set_wd(t, w0 - float(h) * 1e-6)
        ims.append(grab(t)); wds.append(float(t.Get("AP_WD", 0)[1]))
    seg = np.mean(np.asarray(ims, np.float32), 0)
    # 3. heights
    height, info = silk_regions.reconstruct(stack, hs, seg, s1=p["bp"][0], s2=p["bp"][1])
    # 4. every pixel from the image frame nearest to its height
    ih = np.asarray(p["image"], float)
    k = np.abs(height[None] - ih[:, None, None]).argmin(0)
    image = np.take_along_axis(np.asarray(ims), k[None], 0)[0]
    focus_wd_mm = np.asarray(wds)[k] * 1e3
    return dict(image=image.astype(np.uint8), focus_wd_mm=focus_wd_mm, height_um=height.astype(np.float64))
