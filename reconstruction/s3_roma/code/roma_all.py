"""RoMa dense matches for adjacent-tilt pairs of every rotation; saved per pair (pixels in both views + certainty)."""
import sys, os, time, numpy as np, torch
from pathlib import Path
from PIL import Image
sys.path.insert(0, str(Path(__file__).parent)); sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from romatch import roma_outdoor
torch.set_num_threads(8)
STEP = int(sys.argv[2]) if len(sys.argv) > 2 else 1
D = Path(__file__).parent / "data" / sys.argv[1]
import json
meta = json.load(open(D / "meta.json")); names = [f["name"] for f in meta["frames"]]
tilts = sorted({f["tilt_deg"] for f in meta["frames"]}); rots = sorted({f["rot_deg"] for f in meta["frames"]})
tmp = Path(__file__).parent / "tmp_roma"; tmp.mkdir(exist_ok=True); out = D / "roma"; out.mkdir(exist_ok=True)
for n in names:
    im = np.load(D / (n + ".npy")); Image.fromarray(np.stack([im] * 3, -1)).save(tmp / (n + ".png"))
model = roma_outdoor(device="cpu", coarse_res=420, upsample_res=(384, 512), use_custom_corr=False); model.sample_mode = "threshold"  # skip O(N^2) KDE balancing (OOM)
pairs = [("t%02d_r%03d" % (t0, r), "t%02d_r%03d" % (t1, r)) for r in rots for t0, t1 in zip(tilts[:-STEP], tilts[STEP:])]
t00 = time.time()
for k, (a, b) in enumerate(pairs):
    f = out / ("%s__%s.npz" % (a, b))
    if f.is_file(): continue
    warp, cert = model.match(str(tmp / (a + ".png")), str(tmp / (b + ".png")), device="cpu")
    matches, c = model.sample(warp, cert, num=40000)
    pA, pB = model.to_pixel_coordinates(matches, 384, 512, 384, 512)
    np.savez_compressed(f, pA=pA.numpy().astype(np.float32), pB=pB.numpy().astype(np.float32), c=c.numpy().astype(np.float32))
    print("%d/%d %s-%s done, %.0f min elapsed" % (k + 1, len(pairs), a, b, (time.time() - t00) / 60), flush=True)
