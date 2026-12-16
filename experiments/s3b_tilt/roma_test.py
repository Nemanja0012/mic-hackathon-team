import sys, os, time, numpy as np, torch
from pathlib import Path
from PIL import Image
sys.path.insert(0, str(Path(__file__).parent)); sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault("EDMORE", str(Path(__file__).resolve().parents[2] / "EDMORE"))
from scipy.spatial import cKDTree
from cams import load_series
from sparse import triangulate, view_angle
from evalutil import truth_for
from romatch import roma_outdoor
torch.set_num_threads(os.cpu_count())
D = Path(__file__).parent / "data" / (sys.argv[1] if len(sys.argv) > 1 else "S3-b_seed3_fine")
meta, cams, imgs = load_series(D)
names = [c.name for c in cams]
s, gt = truth_for(); tree = cKDTree(gt)
tmp = Path(__file__).parent / "tmp_roma"; tmp.mkdir(exist_ok=True)
for n, im in zip(names, imgs):
    Image.fromarray(np.stack([im] * 3, -1)).save(tmp / (n + ".png"))
t0 = time.time()
model = roma_outdoor(device="cpu", coarse_res=420, upsample_res=(384, 512))
print("model loaded %.0f s" % (time.time() - t0), flush=True)
pairs = [p.split(":") for p in sys.argv[2].split(",")]
for a, b in pairs:
    i, j = names.index(a), names.index(b)
    t0 = time.time()
    warp, cert = model.match(str(tmp / (a + ".png")), str(tmp / (b + ".png")), device="cpu")
    matches, c = model.sample(warp, cert, num=20000)
    H, W = imgs[i].shape
    pA, pB = model.to_pixel_coordinates(matches, H, W, H, W)
    pA, pB = pA.numpy().astype(np.float64), pB.numpy().astype(np.float64)
    X, e = triangulate(cams[i], cams[j], pA, pB)
    ok = (e < 1.0) & (np.abs(X[:, 0]) < 13) & (np.abs(X[:, 1]) < 13) & (X[:, 2] > -1) & (X[:, 2] < 10)
    d, _ = tree.query(X[ok])
    print("%s-%s (%.0f deg) %.0f s: %d matches, %d pass epipolar, within 0.15um: %.3f, 0.3um: %.3f, median err %.0f nm" % (a, b, view_angle(cams[i], cams[j]), time.time() - t0, len(pA), ok.sum(), np.mean(d < .15), np.mean(d < .3), np.median(d) * 1e3), flush=True)
