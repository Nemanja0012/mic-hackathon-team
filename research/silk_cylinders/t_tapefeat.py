import numpy as np, sys, cv2
from scipy import ndimage as ndi
from offline import load, available
from segment import rims, regions
import silk_regions as S
task = sys.argv[1]
for seed in available(task):
    d = load(task, seed); ht = d["h_true"]; mat = d["material"]; h20 = d["a20_h"]
    seg = d["a20"][[np.argmin(abs(h20 - 15)), np.argmin(abs(h20 - 50))]].astype(np.float32).mean(0)
    st, hs = list(d["a120"][::3]), d["a120_h"][::3]
    rim, _ = rims(seg); lab, n = regions(rim); idx = np.arange(1, n + 1)
    tapeval = 1 if (mat == 1).mean() < 0.5 else 0
    is_tape = ndi.mean((mat == tapeval).astype(float), lab, idx) > 0.5
    # features
    cnt = np.bincount(lab.ravel(), minlength=n + 1)[1:]
    Eraw = []
    for f in st:
        g = f.astype(np.float32); bp = cv2.GaussianBlur(g, (0, 0), 1.0) - cv2.GaussianBlur(g, (0, 0), 2.5)
        Eraw.append(np.bincount(lab.ravel(), weights=(bp * bp).ravel(), minlength=n + 1)[1:] / np.maximum(cnt, 1))
    Eraw = np.array(Eraw)
    contrast = Eraw.max(0) / np.median(Eraw, 0)
    inten = ndi.mean(seg, lab, idx)
    g = seg - cv2.GaussianBlur(seg, (0, 0), 3); tex = ndi.mean(g * g, lab, idx) / np.maximum(inten, 1) ** 2
    lv = S.peak_heights(Eraw / np.median(Eraw, 0, keepdims=True), hs)
    rank = np.argsort(np.argsort(lv)) / n
    big = cnt > 2000
    for name, f in (("focus contrast", contrast), ("intensity", inten), ("seg texture", tex * 1e4), ("level rank", rank)):
        a, b = f[is_tape & big], f[~is_tape & big]
        print(f"seed {seed} {name:15s}: tape median {np.median(a):.3g} [{np.percentile(a,10):.3g},{np.percentile(a,90):.3g}]  fibre median {np.median(b):.3g} [{np.percentile(b,10):.3g},{np.percentile(b,90):.3g}]", flush=True)
