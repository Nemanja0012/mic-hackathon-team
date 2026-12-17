"""Dense twin dataset for offline work on silk paper (train seeds only). Per task and seed: a 120 um aperture stack
and a 20 um aperture stack at scan rate 0, the reported WD of every frame, and the truth of the field.

    python collect.py S2-c 5 8301
"""
import sys, time, json
import numpy as np
sys.path.insert(0, "/home/tanacko/Documents/Doktorat/Hakaton/challenges")
from mlm3.sem import open_session, grab, last_truth
from mlm3.sem.score import S2_TASKS

task, seed, port = sys.argv[1], int(sys.argv[2]), int(sys.argv[3])
assert seed < 800, "train seeds only"
OUT = "/home/tanacko/Documents/Doktorat/Hakaton/data/dense"
s = open_session(task, seed, port=port)
tw = s.twin
T = S2_TASKS[task]
tw.Set("DP_IMAGE_STORE", "2048 * 1536"); tw.Set("AP_MAG", T["mag"]); tw.Execute("CMD_SCANRATE0")
w0 = float(tw.Get("AP_WD", 0)[1])
APS = [20, 7, 10, 15, 30, 60, 120]
res = {}
plans = {"a120": (APS.index(120), np.arange(-16.0, 84.01, 2.0)),
         "a20": (APS.index(20), np.arange(-16.0, 84.01, 4.0 if task == "S2-c" else 6.0))}
meta = dict(task=task, seed=seed, w0=w0)
for name, (ap, hs) in plans.items():
    tw.Set("DP_APERTURE", ap)
    frames, wds, shifts = [], [], []
    for h in hs:
        tw.Set("AP_WD", w0 - h * 1e-6)
        frames.append(grab(tw))
        wds.append(float(tw.Get("AP_WD", 0)[1]))
    shifts.append(last_truth(tw, ()).get("aperture_image_shift_m"))
    res[name] = np.array(frames, np.uint8); res[name + "_wd"] = np.array(wds); res[name + "_h"] = hs
    meta[name + "_shift"] = shifts[0]
    meta[name + "_alpha"] = float(tw.Get("AP_TWIN_ALPHA", 0)[1])
    meta[name + "_d50"] = tw.TwinProbe([0, 2e-6, 5e-6, 10e-6, 20e-6, 40e-6])["d50_m"]
L = last_truth(tw)
for k in ("wd_true_m", "material", "height_nm", "normal"):
    res[k] = np.asarray(L[k]).astype(np.float32 if k != "material" else np.uint8)
meta["wd_offset_m"] = L.get("wd_offset_m"); meta["clock"] = s.clock_s
np.savez(f"{OUT}/{task}_s{seed}.npz", **res)
json.dump(meta, open(f"{OUT}/{task}_s{seed}.json", "w"), indent=1, default=str)
print("done", task, seed, meta["a120_alpha"], meta["a20_alpha"], "clock", s.clock_s)
