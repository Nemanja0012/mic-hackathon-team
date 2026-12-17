"""Tilt series of the S2 task field for stereo (train seeds only): tilts 0, +-5, +-10 deg, InLens, 20 um aperture,
two scan rates; saves frames, world position of every pixel (truth, development only) and the clock cost of moves."""
import sys, time, json
import numpy as np
sys.path.insert(0, "/home/tanacko/Documents/Doktorat/Hakaton/challenges")
from mlm3.sem import open_session, grab, last_truth, move_stage, image_angle_deg
from mlm3.sem.score import S2_TASKS
task, seed, port = sys.argv[1], int(sys.argv[2]), int(sys.argv[3])
assert seed < 800
OUT = "/home/tanacko/Documents/Doktorat/Hakaton/data/tilt"
s = open_session(task, seed, port=port); tw = s.twin; T = S2_TASKS[task]
tw.Set("DP_IMAGE_STORE", "2048 * 1536"); tw.Set("AP_MAG", T["mag"]); tw.Set("DP_APERTURE", 0)
w0 = float(tw.Get("AP_WD", 0)[1])
# focus the middle of the relief (paper about 0..70 um above the start WD)
mid = {"S2-c": 30.0, "S2-d": 30.0}[task]
tw.Set("AP_WD", w0 - mid * 1e-6)
res, meta = {}, dict(task=task, seed=seed, w0=w0, angle=image_angle_deg(tw), stage0=list(tw.GetStagePosition()))
for tilt in (0, 5, -5, 10, -10, 0):
    c0 = s.clock_s
    move_stage(tw, t_deg=float(tilt))
    meta[f"move_cost_{tilt}"] = s.clock_s - c0
    for sr in (0, 2):
        tw.Execute("CMD_SCANRATE%d" % sr)
        img = grab(tw); L = last_truth(tw, ("world_nm", "wd_true_m"))
        key = f"t{tilt}_sr{sr}"
        if key in res: key += "_b"
        res[key] = img; res[key + "_world"] = np.asarray(L["world_nm"], np.float32); res[key + "_wd"] = np.asarray(L["wd_true_m"], np.float32)
        meta[key] = dict(stage=list(tw.GetStagePosition()), frame_ms=tw.Get("AP_FRAME_TIME", 0)[1])
np.savez(f"{OUT}/{task}_s{seed}.npz", **res); json.dump(meta, open(f"{OUT}/{task}_s{seed}.json", "w"), indent=1, default=str)
print("done", meta)
