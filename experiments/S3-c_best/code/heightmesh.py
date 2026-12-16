"""Hole-free mesh: highest-surface height grid from the points, small gaps interpolated.  python heightmesh.py points.npy out.ply CELL_UM"""
import sys
import numpy as np, open3d as o3d
from scipy.interpolate import griddata
from scipy.ndimage import median_filter
P, out, s = np.load(sys.argv[1]), sys.argv[2], float(sys.argv[3])
lo = P[:, :2].min(0); ij = np.floor((P[:, :2] - lo) / s).astype(int); nx, ny = ij.max(0) + 1
key = ij[:, 0] * ny + ij[:, 1]
order = np.lexsort((P[:, 2], key)); k, start, n = np.unique(key[order], return_index=True, return_counts=True)
H = np.full(nx * ny, np.nan); H[k] = P[order][start + (3 * n) // 4, 2]       # upper quartile per cell
H = H.reshape(nx, ny)
I, J = np.mgrid[0:nx, 0:ny]; m = np.isfinite(H)
H = griddata((I[m], J[m]), H[m], (I, J), method="linear"); H = np.where(np.isfinite(H), H, griddata((I[m], J[m]), H[m], (I, J), method="nearest"))
H = median_filter(H, 3)
V = np.column_stack([(lo[0] + (I + 0.5) * s).ravel(), (lo[1] + (J + 0.5) * s).ravel(), H.ravel()])
a = (np.arange(nx - 1)[:, None] * ny + np.arange(ny - 1)).ravel()
F = np.concatenate([np.column_stack([a, a + ny, a + ny + 1]), np.column_stack([a, a + ny + 1, a + 1])])
mesh = o3d.geometry.TriangleMesh(o3d.utility.Vector3dVector(V), o3d.utility.Vector3iVector(F)); mesh.compute_vertex_normals()
o3d.io.write_triangle_mesh(out, mesh); print("%s: %d vertices, %d triangles" % (out, len(V), len(F)))
