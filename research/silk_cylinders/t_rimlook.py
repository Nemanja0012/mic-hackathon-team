import numpy as np
from scipy import ndimage as ndi
import matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
from offline import load
from segment import rims, regions, extend_to_upper
d = load("S2-c", 5); ht = d["h_true"]; clean = d["a20"].astype(np.float32).mean(0); mat = d["material"]; del d
rim, th = rims(clean, pct=85); lab, n = regions(rim); idx = np.arange(1, n + 1)
med = ndi.median(ht, lab, idx); ext = extend_to_upper(lab, med, 6)
h = med[ext - 1]; err = h - ht; err -= np.median(err)
s = np.s_[500:800, 700:1100]
fig, ax = plt.subplots(1, 4, figsize=(32, 7))
ax[0].imshow(clean[s], cmap='gray'); ax[0].contour(rim[s], [0.5], colors='y', linewidths=0.5); ax[0].set_title('clean + rim mask')
ax[1].imshow(ht[s], cmap='turbo'); ax[1].set_title('truth')
ax[2].imshow(h[s], cmap='turbo', vmin=ht[s].min(), vmax=ht[s].max()); ax[2].set_title('oracle flat, rim->upper')
ax[3].imshow(np.clip(err[s], -15, 15), cmap='bwr'); ax[3].set_title('error +-15 um')
plt.tight_layout(); plt.savefig('/home/tanacko/Documents/Doktorat/Hakaton/data/rimlook.png', dpi=40)
big = np.abs(err) > 10
print("pixels |err|>10um:", big.mean(), " share of sq error:", (err[big]**2).sum() / (err**2).sum())
print(" of those: on rim band", (big & (lab == 0)).sum() / big.sum(), " material tape", (big & (mat == 1)).sum() / big.sum())
