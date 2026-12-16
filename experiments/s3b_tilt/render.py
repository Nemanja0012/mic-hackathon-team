import numpy as np, matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
P = np.load("fused_v1.npy")
r = np.random.default_rng(0); Q = P[r.choice(len(P), 250000, replace=False)]
fig = plt.figure(figsize=(18, 6))
ax = fig.add_subplot(1, 3, 1); o = np.argsort(Q[:, 2]); s = ax.scatter(Q[o, 0], Q[o, 1], c=Q[o, 2], s=0.3, cmap="viridis"); ax.set_aspect("equal"); ax.set_title("top view, colour = height (um)"); plt.colorbar(s, ax=ax, shrink=0.7)
for k, (el, az) in enumerate(((35, -60), (25, 30))):
    ax = fig.add_subplot(1, 3, k + 2, projection="3d"); Q2 = Q[::3]
    ax.scatter(Q2[:, 0], Q2[:, 1], Q2[:, 2], c=Q2[:, 2], s=0.2, cmap="viridis"); ax.view_init(el, az); ax.set_box_aspect((1, 1, 0.35)); ax.set_title("3-D view %d" % (k + 1))
plt.tight_layout(); plt.savefig("reconstruction_S3-b.png", dpi=90)
