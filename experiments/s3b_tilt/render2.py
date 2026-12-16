import numpy as np, matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
P = np.load("fused_roma_v2.npy"); r = np.random.default_rng(0); P = P[r.choice(len(P), min(len(P), 120000), replace=False)]
fig = plt.figure(figsize=(18, 6))
for i, (el, az) in enumerate([(90, 0), (25, 35), (25, 125)]):
    ax = fig.add_subplot(1, 3, i + 1, projection="3d"); ax.scatter(P[:, 0], P[:, 1], P[:, 2], c=P[:, 2], s=0.3, cmap="viridis")
    ax.view_init(el, az); ax.set_box_aspect((1, 1, 0.4)); ax.set_title(["top", "oblique 1", "oblique 2"][i]); ax.set_xlabel("x um"); ax.set_ylabel("y um"); ax.set_zlabel("z um")
plt.tight_layout(); plt.savefig("reconstruction_S3-b_roma_v2.png", dpi=90)
