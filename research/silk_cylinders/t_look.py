import numpy as np
import matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
from offline import load
from recon import focus_volume, dff, up
d = load("S2-c", 5)
F = focus_volume(d["a120"], 1, 3, 15, 2); hs = d["a120_h"]
h, c = dff(F, hs); H = up(h, 2, d["h_true"].shape)
ht = d["h_true"]; off = np.median(H - ht)
fig, ax = plt.subplots(2, 3, figsize=(24, 13))
ax[0, 0].imshow(ht + off, cmap='turbo', vmin=-15, vmax=85); ax[0, 0].set_title('truth')
ax[0, 1].imshow(H, cmap='turbo', vmin=-15, vmax=85); ax[0, 1].set_title('dff a120')
ax[0, 2].imshow(np.clip(H - ht - off, -30, 30), cmap='bwr'); ax[0, 2].set_title('error')
k = np.argmin(np.abs(hs[:, None] - np.array([10, 30, 50])[None]), 0)
for j, kk in enumerate(k):
    ax[1, j].imshow(d["a120"][kk][400:800, 600:1100], cmap='gray'); ax[1, j].set_title(f"a120 frame h={hs[kk]}")
plt.tight_layout(); plt.savefig('/home/tanacko/Documents/Doktorat/Hakaton/data/look_dff.png', dpi=45)
# focus curves at 5 random fibre pixels
plt.figure(figsize=(12, 4))
rng = np.random.default_rng(0)
for _ in range(6):
    y, x = rng.integers(50, 700), rng.integers(50, 1000)
    plt.plot(hs, F[:, y, x] / F[:, y, x].max(), label=f"true {ht[2*y,2*x]+off:.0f}")
plt.legend(); plt.savefig('/home/tanacko/Documents/Doktorat/Hakaton/data/look_curves.png', dpi=60)
print("offset", off, "hs", hs[0], hs[-1])
