"""Pictures of the S3-d model and of what it recovers of the practice truth (validation only)."""
from pathlib import Path
import numpy as np, matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
from scipy.spatial import cKDTree
from evalutil import truth_for
R = Path(__file__).resolve().parents[1] / "results"
rng = np.random.default_rng(0)
_, gt = truth_for("S3-d", 3); gt = gt[(np.abs(gt[:, 0]) <= 1.5) & (np.abs(gt[:, 1]) <= 1.5)]
g = gt[rng.choice(len(gt), min(len(gt), 90000), replace=False)]
fig = plt.figure(figsize=(18, 8))
for i, (f, name) in enumerate((("roma_model.npy", "RoMa points only"), ("filled_model.npy", "with sphere fill"))):
    d, _ = cKDTree(np.load(R / f)).query(g); ok = d < 0.02
    ax = fig.add_subplot(1, 2, i + 1, projection="3d")
    ax.scatter(g[:, 0], g[:, 1], g[:, 2], c=np.where(ok, "#2a78d6", "#eb6834"), s=0.35, linewidths=0)
    ax.view_init(55, 35); ax.set_box_aspect((1, 1, 0.4)); ax.set_title("%s: %.0f%% of true surface recovered" % (name, 100 * ok.mean()))
    ax.set_xlabel("x (um)"); ax.set_ylabel("y (um)"); ax.set_zticks([])
fig.legend(handles=[Line2D([], [], marker="o", ls="", color="#2a78d6", label="recovered (within 20 nm)"), Line2D([], [], marker="o", ls="", color="#eb6834", label="missed")], loc="lower center", ncol=2, frameon=False)
plt.savefig(R / "recovered_vs_missed.png", dpi=120, bbox_inches="tight")
