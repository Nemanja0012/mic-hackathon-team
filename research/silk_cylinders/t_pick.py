import numpy as np, sys, cv2
from offline import load, available
from silk_regions import reconstruct
for seed in available("S2-d"):
    d = load("S2-d", seed); ht = d["h_true"] + d["meta"]["w0"] * 1e6
    a20, h20 = d["a20"], d["a20_h"]
    sel = (h20 >= -10) & (h20 <= 70); fr = a20[sel]; hf = h20[sel]
    h, _ = reconstruct(list(d["a120"][::3]), d["a120_h"][::3], fr.astype(np.float32).mean(0), s1=2, s2=5)
    h = h + np.median(ht - h)   # offline only: put the estimate in the frames' height units (offset is free)
    out = {}
    k_h = np.abs(h[None] - hf[:, None, None]).argmin(0)
    out["by estimated height"] = k_h
    for s1, s2, win in ((1, 2.5, 31), (1, 2.5, 61), (1.5, 4, 61)):
        S = []
        for f in fr:
            g = f.astype(np.float32); bp = cv2.GaussianBlur(g, (0, 0), s1) - cv2.GaussianBlur(g, (0, 0), s2)
            S.append(cv2.blur(bp * bp, (win, win)))
        S = np.array(S); out[f"sharpest bp{s1},{s2} win{win}"] = S.argmax(0)
        # combined: sharpest among frames within +-9 um of the estimated height
        near = np.abs(hf[:, None, None] - h[None]) <= 9
        out[f"sharpest near height bp{s1},{s2} win{win}"] = np.where(near, S, -1).argmax(0)
        del S
    for name, k in out.items():
        err = hf[k] - ht
        print(f"seed {seed} {name:40s}: within 4 um {np.mean(np.abs(err) <= 4):.3f}  within 3 um {np.mean(np.abs(err) <= 3):.3f}", flush=True)
