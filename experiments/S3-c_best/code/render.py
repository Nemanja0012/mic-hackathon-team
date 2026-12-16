"""Pictures of the S3-c model and of what it recovers of the practice truth (validation only)."""
from pathlib import Path
import numpy as np, matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
from scipy.spatial import cKDTree
from evalutil import truth_for
R = Path(__file__).resolve().parents[1] / "results"
rng = np.random.default_rng(0)
P = np.load(R / "roma_model.npy"); Ps = P[rng.choice(len(P), min(len(P), 120000), replace=False)]
_, gt = truth_for("S3-c", 3); gt = gt[(np.abs(gt[:, 0]) <= 5) & (np.abs(gt[:, 1]) <= 5)]
g = gt[rng.choice(len(gt), min(len(gt), 90000), replace=False)]
d, _ = cKDTree(P).query(g); ok = d < 0.08
fig = plt.figure(figsize=(18, 8))
for i, (X, c, title, kw) in enumerate(((Ps, Ps[:, 2], "Model, coloured by height", dict(cmap="Blues", vmin=np.percentile(Ps[:, 2], 1) - 1.5)),
                                       (g, np.where(ok, "#2a78d6", "#eb6834"), "True surface: %.0f%% recovered" % (100 * ok.mean()), {}))):
    ax = fig.add_subplot(1, 2, i + 1, projection="3d")
    ax.scatter(X[:, 0], X[:, 1], X[:, 2], c=c, s=0.35, linewidths=0, **kw)
    ax.view_init(55, 35); ax.set_box_aspect((1, 1, 0.4)); ax.set_title(title); ax.set_xlabel("x (um)"); ax.set_ylabel("y (um)"); ax.set_zticks([])
fig.legend(handles=[Line2D([], [], marker="o", ls="", color="#2a78d6", label="recovered (within 80 nm)"), Line2D([], [], marker="o", ls="", color="#eb6834", label="missed")], loc="lower right", ncol=2, frameon=False)
plt.savefig(R / "model_and_coverage.png", dpi=120, bbox_inches="tight")
print("model z range %.2f to %.2f um" % (P[:, 2].min(), P[:, 2].max()))
