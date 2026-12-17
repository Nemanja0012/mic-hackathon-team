import numpy as np, sys
import matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
from offline import load
from recon import focus_volume, _ds
task, seed = sys.argv[1], int(sys.argv[2])
d = load(task, seed); w0 = d["meta"]["w0"] * 1e6
ht = _ds(d["h_true"], 2) + w0          # true height in the frames' height units
fig, axs = plt.subplots(1, 2, figsize=(16, 5))
for ax, name in zip(axs, ("a120", "a20")):
    hs = d[name + "_h"]
    for (s1, s2) in ((0.7, 1.5), (1, 3), (2, 5)):
        F = focus_volume(d[name], s1, s2, 3, 2)
        for lo in range(-10, 70, 10):
            m = (ht >= lo) & (ht < lo + 4)
            if m.sum() < 500: continue
            c = F[:, m].mean(1); 
            if s1 == 1: ax.plot(hs, c / c.max(), label=f"true {lo}-{lo+4}")
            print(name, s1, s2, f"true {lo:3d}: peak at {hs[c.argmax()]:5.1f}  contrast {c.max()/c.min():.2f}")
    ax.legend(fontsize=7); ax.set_title(name)
plt.savefig(f'/home/tanacko/Documents/Doktorat/Hakaton/data/bands_{task}.png', dpi=60)
