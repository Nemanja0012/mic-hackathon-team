"""Acquire a tilt x rotation series of one S3 region (5 kV, InLens, 512 x 384, one WD setting per view).

Per frame we save the image (PNG + npy) and the metadata a scaled-orthographic SfM needs: tilt, rotation, stage
position, WD, pixel size, image angle. The per-pixel truth (practice seeds only) goes to a separate file, only for
validating the reconstruction, never used by it.

usage: python acquire.py [task] [seed] [backend] [tilts comma-sep] [rots comma-sep]
"""
import sys, os, json, time
from pathlib import Path
import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
os.environ.setdefault("EDMORE", str(ROOT.parent / "EDMORE"))
from mlm3.sem import open_session, grab, last_truth, set_kv, image_angle_deg
from mlm3.sem.score import S3_TASKS

TASK = sys.argv[1] if len(sys.argv) > 1 else "S3-b"
SEED = int(sys.argv[2]) if len(sys.argv) > 2 else 3
BACKEND = sys.argv[3] if len(sys.argv) > 3 else "harness"
TILTS = [float(x) for x in (sys.argv[4] if len(sys.argv) > 4 else "0,15,30,45,60").split(",")]
ROTS = [float(x) for x in (sys.argv[5] if len(sys.argv) > 5 else "0,90,180,270").split(",")]
SCANRATE = int(os.environ.get("SCANRATE", "5"))
OUT = Path(__file__).parent / "data" / ("%s_seed%d%s" % (TASK, SEED, os.environ.get("TAG", "")))
OUT.mkdir(parents=True, exist_ok=True)

s = open_session(TASK, SEED, prefer=BACKEND, **({"port": int(os.environ.get("PORT", "8400"))} if BACKEND == "edmore" else {}))
if BACKEND == "edmore" and s.backend != "edmore": sys.exit("ERROR: no EDMORE twin answered, the session fell back to the harness; stopping")
twin = s.twin
T = S3_TASKS[TASK]
FIELD_UM = 1.3 * T["roi_um"]
set_kv(twin, 5.0)
twin.Set("DP_DETECTOR_TYPE", "InLens")
twin.Set("DP_IMAGE_STORE", "512 * 384")
twin.Set("AP_MAG", 1003.4e-3 / (FIELD_UM * 1e-6))
twin.Execute("CMD_SCANRATE%d" % SCANRATE)
PX_UM = float(twin.Get("AP_PIXEL_SIZE", 0)[1]) * 1e6
ANGLE = image_angle_deg(twin)
print(TASK, "field %.2f um, pixel %.1f nm, image angle %.2f deg, roi from pivot %s" % (FIELD_UM, PX_UM * 1e3, ANGLE, np.round(s.roi_um, 1)))


def sharp(im):
    from scipy.ndimage import laplace, uniform_filter
    f = uniform_filter(im.astype(float), 2)
    return float(np.mean(laplace(f) ** 2) / (f.mean() + 1))


# one focus correction at 0 deg (stub-surface focus plus a small hidden error), then the same WD rule for every view
twin.Execute("CMD_SCANRATE5")        # fast scan for the focus search
s.goto_region(0)
wd0 = float(twin.Get("AP_WD", 0)[1])
d_um = np.linspace(-8, 8, 9)
sh = []
for d in d_um:
    twin.Set("AP_WD", wd0 + d * 1e-6)
    sh.append(sharp(grab(twin)))
k = int(np.clip(np.argmax(sh), 1, len(sh) - 2))
a, b, c = sh[k - 1], sh[k], sh[k + 1]
CORR = (d_um[k] + 0.5 * (a - c) / (a - 2 * b + c) * (d_um[1] - d_um[0])) * 1e-6
print("focus correction %.2f um" % (CORR * 1e6))

twin.Execute("CMD_SCANRATE%d" % SCANRATE)   # the low-noise rate for the series
meta = dict(task=TASK, seed=SEED, backend=s.backend, scanrate=SCANRATE, kv=5.0, detector="InLens", store="512 * 384", field_um=FIELD_UM,
            pixel_um=PX_UM, image_angle_deg=ANGLE, roi_um=list(s.roi_um), pivot_mm=list(s.pivot_mm()),
            focus_corr_m=CORR, tau_nm=T["tau_nm"], roi_size_um=T["roi_um"], frames=[])
truth = {}
t0 = time.time()
_seq = [(t, r) for t in TILTS for r in ROTS]
if os.environ.get("ORDER") == "rot":   # one rotation at a time, tilts snaking up and down (fewer long stage moves)
    _seq = [(t, r) for k, r in enumerate(ROTS) for t in (TILTS if k % 2 == 0 else TILTS[::-1])]
for tilt, rot in _seq:
    if True:
        rise = s.goto_region(tilt, rot, wd_correction_m=CORR)
        img = grab(twin)
        _, x, y, z, t_, r_, m_ = twin.GetStagePosition()
        wd = float(twin.Get("AP_WD", 0)[1])
        name = "t%02d_r%03d" % (tilt, rot)
        Image.fromarray(img).save(OUT / (name + ".png"))
        np.save(OUT / (name + ".npy"), img)
        meta["frames"].append(dict(name=name, tilt_deg=tilt, rot_deg=rot, stage_x_mm=x * 1e3, stage_y_mm=y * 1e3,
                                   stage_z_mm=z * 1e3, stage_t_deg=t_, stage_r_deg=r_, wd_mm=wd * 1e3, rise_um=rise,
                                   pixel_um=float(twin.Get("AP_PIXEL_SIZE", 0)[1]) * 1e6,
                                   image_angle_deg=image_angle_deg(twin), clock_s=s.clock_s))
        try:
            L = last_truth(twin, ("height_nm",))
            truth[name] = L["height_nm"].astype(np.float32)
        except Exception as ex:
            pass
        print("%s  rise %8.1f um  WD %.4f mm  clock %.0f s  wall %.0f s" % (name, rise, wd * 1e3, s.clock_s, time.time() - t0), flush=True)
meta["total_clock_s"] = s.clock_s
json.dump(meta, open(OUT / "meta.json", "w"), indent=1)
if truth:
    np.savez_compressed(OUT / "truth_height_um_VALIDATION_ONLY.npz", **{k: v * 1e-3 for k, v in truth.items()})
print("saved", len(meta["frames"]), "frames to", OUT, "| instrument time %.0f s" % s.clock_s)
