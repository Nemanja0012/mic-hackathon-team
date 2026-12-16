"""Pictures of the S3-a model and of what it recovers of the practice truth (validation only)."""
from pathlib import Path
import numpy as np, matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
from scipy.spatial import cKDTree
from evalutil import truth_for
R = Path(__file__).resolve().parents[1] / "results"
rng = np.random.default_rng(0)
P = np.load(R / "fused_roma_best.npy"); Ps = P[rng.choice(len(P), min(len(P), 120000), replace=False)]
def view(fig, pos, X, c, el, az, title, **kw):
    ax = fig.add_subplot(*pos, projection="3d"); h = ax.scatter(X[:, 0], X[:, 1], X[:, 2], c=c, s=0.35, linewidths=0, **kw)
    ax.view_init(el, az); ax.set_box_aspect((1, 1, 0.3)); ax.set_title(title); ax.set_xlabel("x (um)"); ax.set_ylabel("y (um)"); ax.set_zticks([])
    return h
fig = plt.figure(figsize=(18, 6))
lo, hi = np.percentile(Ps[:, 2], [1, 99])
for i, (el, az, t) in enumerate(((90, -90, "top"), (35, 35, "oblique 1"), (35, 215, "oblique 2"))):
    h = view(fig, (1, 3, i + 1), Ps, Ps[:, 2], el, az, t, cmap="Blues", vmin=lo - 0.4 * (hi - lo), vmax=hi)
fig.colorbar(h, ax=fig.axes, shrink=0.6, label="height z (um)")
plt.savefig(R / "3D_model.png", dpi=120, bbox_inches="tight"); plt.close()
_, gt = truth_for("S3-a", 3); gt = gt[(np.abs(gt[:, 0]) <= 1.0) & (np.abs(gt[:, 1]) <= 1.0)]
g = gt[rng.choice(len(gt), min(len(gt), 90000), replace=False)]
d, _ = cKDTree(P + np.array([-0.001, 0.0, -0.041])).query(g); ok = d < 0.015    # offset found by the scorer
fig = plt.figure(figsize=(10, 8))
view(fig, (1, 1, 1), g, np.where(ok, "#2a78d6", "#eb6834"), 55, 35, "True surface: recovered (within 15 nm) or missed")
fig.legend(handles=[Line2D([], [], marker="o", ls="", color="#2a78d6", label="recovered"), Line2D([], [], marker="o", ls="", color="#eb6834", label="missed")], loc="lower center", ncol=2, frameon=False)
plt.savefig(R / "recovered_vs_missed.png", dpi=130, bbox_inches="tight"); plt.close()
