"""Comparison graphs for the S3-b runs (numbers from comparison_S3-b.md) and renders of the best model."""
import numpy as np, matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
from scipy.spatial import cKDTree
from evalutil import truth_for
BLUE, AQUA, YEL, ORANGE = "#2a78d6", "#1baf7a", "#eda100", "#eb6834"
plt.rcParams.update({"font.size": 10, "axes.spines.top": False, "axes.spines.right": False, "figure.facecolor": "#fcfcfb",
                     "axes.facecolor": "#fcfcfb", "axes.edgecolor": "#b5b4ae", "grid.color": "#e6e5e0"})
# name, F, precision, recall, side, score, group
R = [("RoMa 24 pairs, loose (best)", .809, .833, .787, .754, .599, 0), ("RoMa 24 pairs, strict (v1)", .806, .887, .738, .652, .597, 0),
     ("RoMa 44 pairs, strict (v2)", .802, .842, .765, .741, .593, 0), ("RoMa 44 pairs, loose", .790, .780, .801, .808, .585, 0),
     ("RoMa 24 pairs, 1-pair agreement", .780, .725, .843, .882, .577, 0), ("InLens + BSE as check", .786, .818, .755, .786, .410, 1),
     ("InLens + BSE pooled", .781, .832, .736, .707, .408, 1), ("BSE only", .291, .290, .293, .661, .186, 1),
     ("Plane-sweep, low noise", .659, .700, .623, .461, .422, 2), ("Plane-sweep, first model", .650, .684, .619, .455, .481, 2),
     ("Signed-distance mesh", .584, None, None, None, .432, 2), ("Poisson mesh", .583, .539, .635, None, .431, 2)]
names = [r[0] for r in R]; y = np.arange(len(R))
fig, ax = plt.subplots(1, 3, figsize=(16, 7), sharey=True)
for a, col, title, c in zip(ax, (1, 4, 5), ("F-score (quality)", "Side recall (cube walls)", "Score (quality with time penalty)"), (BLUE, AQUA, BLUE)):
    v = [r[col] for r in R]; a.barh(y, [x or 0 for x in v], height=0.65, color=c)
    for i, x in enumerate(v):
        a.text((x or 0) + 0.012, i, "%.3f" % x if x is not None else "not measured", va="center", fontsize=8.5, color="#3d3d3a")
    a.set_xlim(0, 1.08); a.set_title(title, loc="left"); a.xaxis.grid(True); a.set_axisbelow(True)
ax[0].set_yticks(y, names); ax[0].invert_yaxis()
fig.suptitle("S3-b, practice seed 3: all reconstruction methods", x=0.01, ha="left", fontsize=13)
plt.tight_layout(); plt.savefig("graphs/1_method_comparison.png", dpi=130); plt.close()

fig, a = plt.subplots(figsize=(9, 7))
for g, (lab, c, mk) in enumerate((("RoMa, InLens", BLUE, "o"), ("with BSE", AQUA, "s"), ("earlier matcher / meshes", YEL, "^"))):
    p = [r for r in R if r[6] == g and r[2] is not None]
    a.scatter([r[3] for r in p], [r[2] for r in p], s=80, c=c, marker=mk, label=lab, edgecolors="#fcfcfb", linewidths=1.5, zorder=3)
rec = np.linspace(0.2, 0.99, 200)
for f in (0.6, 0.7, 0.8):
    pr = f * rec / (2 * rec - f); m = (pr > 0) & (pr <= 0.95) & (pr >= 0.25) & (2 * rec > f)
    a.plot(rec[m], pr[m], color="#c9c8c1", lw=1, zorder=1); a.text(rec[m][-1], pr[m][-1], " F=%.1f" % f, fontsize=8, color="#6b6a65")
for n, dx, dy in (("RoMa 24 pairs, loose (best)", 8, 8), ("RoMa 24 pairs, strict (v1)", -60, 10), ("RoMa 24 pairs, 1-pair agreement", -30, -16), ("BSE only", 8, 0), ("Plane-sweep, first model", -110, 8), ("Poisson mesh", 8, -10)):
    r = R[names.index(n)]; a.annotate(n.replace("RoMa 24 pairs, ", ""), (r[3], r[2]), xytext=(dx, dy), textcoords="offset points", fontsize=8.5)
a.set_xlabel("recall (share of the true surface recovered)"); a.set_ylabel("precision (share of points that are correct)")
a.set_xlim(0.25, 1.0); a.set_ylim(0.25, 0.95); a.grid(True); a.set_axisbelow(True); a.legend(frameon=False, loc="upper left")
a.set_title("Precision against recall (upper right is better)", loc="left")
plt.tight_layout(); plt.savefig("graphs/2_precision_recall.png", dpi=130); plt.close()

# renders
_, gt = truth_for(); gt = gt[(np.abs(gt[:, 0]) <= 12.5) & (np.abs(gt[:, 1]) <= 12.5)]
rng = np.random.default_rng(0); g = gt[rng.choice(len(gt), 90000, replace=False)]
def scatter3(fig, pos, P, c, el, az, title, **kw):
    ax = fig.add_subplot(*pos, projection="3d"); h = ax.scatter(P[:, 0], P[:, 1], P[:, 2], c=c, s=0.35, linewidths=0, **kw)
    ax.view_init(el, az); ax.set_box_aspect((1, 1, 0.4)); ax.set_title(title); ax.set_xlabel("x (um)"); ax.set_ylabel("y (um)"); ax.set_zlim(0, 9); ax.set_zticks([] if el == 90 else [0, 3, 6, 9]); ax.set_zlabel(""); return h
B = np.load("fused_roma_best.npy"); Bs = B[rng.choice(len(B), 120000, replace=False)]
fig = plt.figure(figsize=(18, 6))
for i, (el, az, t) in enumerate(((90, -90, "top"), (28, 35, "oblique 1"), (28, 215, "oblique 2"))):
    h = scatter3(fig, (1, 3, i + 1), Bs, Bs[:, 2], el, az, t, cmap="Blues", vmin=-3, vmax=8)
fig.colorbar(h, ax=fig.axes, shrink=0.6, label="height z (um)"); fig.suptitle("Best 3D model (F 0.809)", x=0.02, ha="left")
plt.savefig("graphs/3_best_model_3D.png", dpi=120, bbox_inches="tight"); plt.close()

fig = plt.figure(figsize=(16, 7.5))
for i, (f, t) in enumerate((("fused_v1.npy", "First model (plane sweep)"), ("fused_roma_best.npy", "Best model (RoMa)"))):
    d, _ = cKDTree(np.load(f)).query(g); ok = d < 0.15
    scatter3(fig, (1, 2, i + 1), g, np.where(ok, BLUE, ORANGE), 35, 35, "%s: %.0f%% of true surface recovered" % (t, 100 * ok.mean()))
from matplotlib.lines import Line2D
fig.legend(handles=[Line2D([], [], marker="o", ls="", color=BLUE, label="recovered (within 150 nm)"), Line2D([], [], marker="o", ls="", color=ORANGE, label="missed")], loc="lower center", ncol=2, frameon=False)
plt.savefig("graphs/4_recovered_vs_missed.png", dpi=120, bbox_inches="tight"); plt.close()
print("done")
