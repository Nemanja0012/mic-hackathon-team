"""Shaded pictures of a mesh PLY (decimated for drawing).  python render_mesh.py mesh.ply out.png 'title'"""
import sys
import numpy as np, open3d as o3d, matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
from mpl_toolkits.mplot3d.art3d import Poly3DCollection
m = o3d.io.read_triangle_mesh(sys.argv[1]).simplify_quadric_decimation(90000)
V, F = np.asarray(m.vertices), np.asarray(m.triangles)
T = V[F]
n = np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0]); n /= np.linalg.norm(n, axis=1)[:, None] + 1e-12
light = np.array([0.4, -0.5, 0.77]); light /= np.linalg.norm(light)
sh = 0.3 + 0.7 * np.abs(n @ light)
col = np.clip(np.array([0.55, 0.70, 0.90]) * sh[:, None], 0, 1)
lo, hi = V.min(0), V.max(0)
fig = plt.figure(figsize=(16, 7))
for i, (el, az) in enumerate(((60, -60), (30, 40))):
    ax = fig.add_subplot(1, 2, i + 1, projection="3d")
    ax.add_collection3d(Poly3DCollection(T, facecolors=col, edgecolors=col, linewidths=0.1))
    ax.set_xlim(lo[0], hi[0]); ax.set_ylim(lo[1], hi[1]); ax.set_zlim(lo[2], hi[2])
    ax.set_box_aspect(tuple(hi - lo)); ax.view_init(el, az); ax.set_xlabel("x (um)"); ax.set_ylabel("y (um)"); ax.set_zticks([])
fig.suptitle(sys.argv[3])
plt.tight_layout(); plt.savefig(sys.argv[2], dpi=120)
