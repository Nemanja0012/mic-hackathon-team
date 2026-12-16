"""Matcher speed test: RoMa on chosen tilt steps / resolutions -> data/roma_<tag>/, with time per pair."""
import sys, os, time, json, numpy as np, torch
from pathlib import Path
from PIL import Image
from romatch import roma_outdoor
torch.set_num_threads(os.cpu_count())
D, tag, tilts, coarse, up = Path(sys.argv[1]), sys.argv[2], [int(x) for x in sys.argv[3].split(",")], int(sys.argv[4]), float(sys.argv[5])
num = int(sys.argv[6]) if len(sys.argv) > 6 else 40000
out = D / ("roma_" + tag); out.mkdir(exist_ok=True)
meta = json.load(open(D / "meta.json")); rots = sorted({int(f["rot_deg"]) for f in meta["frames"]})
H, W = int(round(384 * up / 8) * 8), int(round(512 * up / 8) * 8)
model = roma_outdoor(device="cpu", coarse_res=coarse, upsample_res=(H, W)); model.sample_mode = "threshold"
t0 = time.time(); n = 0
for r in rots:
    for a, b in zip(tilts[:-1], tilts[1:]):
        A, B = "t%02d_r%03d" % (a, r), "t%02d_r%03d" % (b, r)
        warp, cert = model.match(str(D / (A + ".png")), str(D / (B + ".png")), device="cpu")
        m, c = model.sample(warp, cert, num=num)
        pA, pB = model.to_pixel_coordinates(m, 384, 512, 384, 512)
        np.savez_compressed(out / ("%s__%s.npz" % (A, B)), pA=pA.numpy().astype(np.float32), pB=pB.numpy().astype(np.float32), c=c.numpy().astype(np.float32))
        n += 1
print("TIME %s %s: %d pairs, %.1f s per pair" % (D.name, tag, n, (time.time() - t0) / n), flush=True)
