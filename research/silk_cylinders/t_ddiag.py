import numpy as np
from scipy import ndimage as ndi
from offline import load, available
from segment import rims, regions
import silk_regions as S
for seed in available("S2-d"):
    d = load("S2-d", seed); ht = d["h_true"] + d["meta"]["w0"] * 1e6; h20 = d["a20_h"]
    seg = d["a20"][(h20 >= -10) & (h20 <= 70)].astype(np.float32).mean(0)
    st, hs = list(d["a120"][::3]), d["a120_h"][::3]
    rim, _ = rims(seg); lab, n = regions(rim); idx = np.arange(1, n + 1)
    E = S.region_energy(st, lab, n, 2, 5); level = S.peak_heights(E, hs)
    cnt = np.bincount(lab.ravel(), minlength=n + 1)[1:]
    tm = ndi.median(ht, lab, idx); tsd = ndi.standard_deviation(ht, lab, idx)
    off = np.median(level - tm); err = level - tm - off
    print(f"seed {seed}: {n} regions, rim {rim.mean()*100:.0f}% of px, unlabelled {np.mean(lab==0)*100:.0f}%")
    o = np.argsort(-cnt)[:12]
    for i in o:
        pk = E[:, i]
        print(f"  region {i+1:3d} {cnt[i]/lab.size*100:5.1f}% px  true {tm[i]:6.1f} (sd {tsd[i]:4.1f})  est {level[i]-off:6.1f}  err {err[i]:+6.1f}  peak/median {pk.max():.2f}  peak frame {hs[pk.argmax()]:.0f}")
