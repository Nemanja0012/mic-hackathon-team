"""aBSD (backscatter) segment frames A, B, C, D at the same stage poses as the InLens series (5 kV, 512 x 384).
Same focus correction as the InLens run. usage: python acquire_absd.py REF_DATA_FOLDER OUT_TAG [tilts] [rots]"""
import sys, os, json, time
from pathlib import Path
import numpy as np
from PIL import Image
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT)); os.environ.setdefault("EDMORE", str(ROOT.parent / "EDMORE"))
from mlm3.sem import open_session, grab, set_kv, image_angle_deg
from mlm3.sem.score import S3_TASKS
REF = Path(__file__).parent / "data" / sys.argv[1]; ref = json.load(open(REF / "meta.json"))
OUT = Path(__file__).parent / "data" / sys.argv[2]; OUT.mkdir(parents=True, exist_ok=True)
frames = ref["frames"]
if len(sys.argv) > 3:
    tl = [float(x) for x in sys.argv[3].split(",")]; rl = [float(x) for x in sys.argv[4].split(",")]
    frames = [f for f in frames if f["tilt_deg"] in tl and f["rot_deg"] in rl]
SCANRATE = int(os.environ.get("SCANRATE", "9"))
s = open_session(ref["task"], ref["seed"], prefer="harness"); twin = s.twin
set_kv(twin, 5.0); twin.Set("DP_DETECTOR_TYPE", "aBSD"); twin.Set("DP_IMAGE_STORE", "512 * 384")
twin.Set("AP_MAG", 1003.4e-3 / (ref["field_um"] * 1e-6)); twin.Execute("CMD_SCANRATE%d" % SCANRATE)
CORR = ref["focus_corr_m"]
meta = dict(ref, detector="aBSD", scanrate=SCANRATE, frames=[]); t0 = time.time()
for f in frames:
    rise = s.goto_region(f["tilt_deg"], f["rot_deg"], wd_correction_m=CORR)
    _, x, y, z, t_, r_, m_ = twin.GetStagePosition(); wd = float(twin.Get("AP_WD", 0)[1]); name = f["name"]
    for seg in "ABCD":
        twin.Set("DP_ABSD_SEGMENT", seg); im = grab(twin); np.save(OUT / ("%s_%s.npy" % (name, seg)), im)
        Image.fromarray(im).save(OUT / ("%s_%s.png" % (name, seg)))
    meta["frames"].append(dict(f, stage_x_mm=x * 1e3, stage_y_mm=y * 1e3, stage_z_mm=z * 1e3, stage_t_deg=t_, stage_r_deg=r_, wd_mm=wd * 1e3, rise_um=rise, clock_s=s.clock_s))
    print("%s clock %.0f s wall %.0f s  dstage %.4f" % (name, s.clock_s, time.time() - t0, abs(x * 1e3 - f["stage_x_mm"])), flush=True)
meta["total_clock_s"] = s.clock_s; json.dump(meta, open(OUT / "meta.json", "w"), indent=1)
print("saved", len(meta["frames"]), "views | instrument time %.0f s" % s.clock_s)
