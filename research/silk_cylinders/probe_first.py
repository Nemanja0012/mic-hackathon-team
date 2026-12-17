"""First look: one S2-c / S2-d frame at the starting WD on the twin, with its truth (train seed), and timings."""
import sys, time, json
import numpy as np
sys.path.insert(0, "/home/tanacko/Documents/Doktorat/Hakaton/challenges")
from mlm3.sem import open_session, grab, last_truth
from mlm3.sem.score import S2_TASKS

task, seed = sys.argv[1], int(sys.argv[2])
out = "/home/tanacko/Documents/Doktorat/Hakaton/data"
t0 = time.time()
s = open_session(task, seed)
print("open", time.time() - t0, "clock", s.clock_s)
tw = s.twin
T = S2_TASKS[task]
tw.Set("DP_IMAGE_STORE", "2048 * 1536"); tw.Set("AP_MAG", T["mag"]); tw.Set("DP_APERTURE", 0)
info = {}
for k in ("AP_WD", "AP_PIXEL_SIZE", "AP_APERTURESIZE", "AP_ACTUALKV", "AP_TWIN_CONDENSER", "AP_TWIN_ALPHA", "AP_IPROBE"):
    info[k] = tw.Get(k, 0)[1]
for sr in (0, 1, 2, 3, 5, 7):
    tw.Execute("CMD_SCANRATE%d" % sr); info["frame_ms_sr%d" % sr] = tw.Get("AP_FRAME_TIME", 0)[1]
tw.Execute("CMD_SCANRATE3")
t1 = time.time(); img = grab(tw); print("grab wall", time.time() - t1, "clock", s.clock_s)
L = last_truth(tw)
print({k: (np.shape(v) if hasattr(v, "shape") else v) for k, v in L.items()})
np.savez_compressed(f"{out}/{task}_s{seed}_first.npz", img=img, **{k: np.asarray(v) for k, v in L.items() if hasattr(v, "shape")})
print(json.dumps({k: str(v) for k, v in info.items()}, indent=1))
print("probe d50 vs defocus:", tw.TwinProbe([-40e-6, -20e-6, -10e-6, -5e-6, 0, 5e-6, 10e-6, 20e-6, 40e-6]))
