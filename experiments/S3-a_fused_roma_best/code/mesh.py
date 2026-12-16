"""Triangle meshes (PLY, um).
  spheres mode: python mesh.py spheres spheres_xyzr.npy points.npy out.ply   icospheres + substrate, visible faces only
  cloud mode:   python mesh.py cloud points.npy out.ply SPACING_UM          Poisson surface, trimmed to the points"""
import sys
import numpy as np, open3d as o3d
from scipy.spatial import cKDTree


def save(V, F, out):
    m = o3d.geometry.TriangleMesh(o3d.utility.Vector3dVector(V), o3d.utility.Vector3iVector(F))
    m.remove_unreferenced_vertices()
    m.compute_vertex_normals()
    o3d.io.write_triangle_mesh(out, m)
    print("%s: %d vertices, %d triangles" % (out, len(m.vertices), len(m.triangles)))


if sys.argv[1] == "spheres":
    sph, P, out = np.load(sys.argv[2]), np.load(sys.argv[3]), sys.argv[4]
    base = o3d.geometry.TriangleMesh.create_icosahedron(1.0).subdivide_loop(4)
    bv = np.asarray(base.vertices)
    bv = bv / np.linalg.norm(bv, axis=1)[:, None]
    bf = np.asarray(base.triangles)
    z0 = float(P[:, 2].min())
    V, F, n = [], [], 0
    for x, y, z, R in sph:
        V.append(bv * R + [x, y, z])
        F.append(bf + n)
        n += len(bv)
    step = 0.008                                          # substrate grid
    g = np.arange(-1.0, 1.0 + step / 2, step)
    k = len(g)
    X, Y = np.meshgrid(g, g)
    V.append(np.column_stack([X.ravel(), Y.ravel(), np.full(k * k, z0)]))
    i = (np.arange(k - 1)[:, None] * k + np.arange(k - 1)).ravel() + n
    F.append(np.concatenate([np.column_stack([i, i + 1, i + k + 1]), np.column_stack([i, i + k + 1, i + k])]))
    V, F = np.concatenate(V), np.concatenate(F)
    # keep the faces whose centre lies on the visible surface points (same visibility rule as the point model)
    d, _ = cKDTree(P).query(V[F].mean(1), workers=-1)
    save(V, F[d < 0.007], out)
else:
    P, out, sp = np.load(sys.argv[2]), sys.argv[3], float(sys.argv[4])
    pc = o3d.geometry.PointCloud(o3d.utility.Vector3dVector(P)).voxel_down_sample(sp)
    pc.estimate_normals(o3d.geometry.KDTreeSearchParamHybrid(radius=8 * sp, max_nn=40))
    pc.orient_normals_towards_camera_location(np.array([0.0, 0.0, 1000.0]))     # everything is seen from above
    m, _ = o3d.geometry.TriangleMesh.create_from_point_cloud_poisson(pc, depth=9)
    V, F = np.asarray(m.vertices), np.asarray(m.triangles)
    d, _ = cKDTree(P).query(V, workers=-1)
    save(V, F[(d[F] < 3 * sp).all(1)], out)               # drop surface invented away from measured points
