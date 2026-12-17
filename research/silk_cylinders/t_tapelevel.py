import numpy as np, sys, cv2
from scipy import ndimage as ndi
from offline import load, available
from segment import rims, regions
import silk_regions as S
for seed in available("S2-c"):
    d = load("S2-c", seed); ht = d["h_true"] + d["meta"]["w0"] * 1e6; h20 = d["a20_h"]
    seg = d["a20"][[np.argmin(abs(h20 - 15)), np.argmin(abs(h20 - 50))]].astype(np.float32).mean(0)
    rim, _ = rims(seg); lab, n = regions(rim)
    is_tape = S.tape_regions(seg, lab, n)
    tm = is_tape[np.maximum(lab, 1) - 1] & (lab > 0)
    true_tape = np.median(ht[tm])
    out = [f"seed {seed}: true tape {true_tape:.1f}"]
    for stack, sh in (("a120", 1), ("a20", 1)):
        hs = d[stack + "_h"]
        for er in (0, 10, 25):
            m = ndi.binary_erosion(tm, iterations=er) if er else tm
            for s1, s2 in ((1, 2.5), (2, 5), (4, 10)):
                c = []
                for f in d[stack]:
                    g = f.astype(np.float32); bp = cv2.GaussianBlur(g, (0, 0), s1) - cv2.GaussianBlur(g, (0, 0), s2)
                    c.append((bp * bp)[m].mean())
                c = np.array(c); c /= np.median(c)
                lv = S.peak_heights(c[:, None], hs)[0]
                out.append(f"{stack} er{er} bp{s1}: {lv - true_tape:+.1f}")
    print("  ".join(out), flush=True)
