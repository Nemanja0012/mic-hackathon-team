"""Triangle mesh (PLY, um) from a point cloud by ball pivoting.  python mesh.py points.npy out.ply SPACING_UM"""
import sys
import numpy as np, open3d as o3d
P, out, sp = np.load(sys.argv[1]), sys.argv[2], float(sys.argv[3])
pc = o3d.geometry.PointCloud(o3d.utility.Vector3dVector(P)).voxel_down_sample(sp)
pc.estimate_normals(o3d.geometry.KDTreeSearchParamHybrid(radius=5 * sp, max_nn=40))
pc.orient_normals_consistent_tangent_plane(15)
m = o3d.geometry.TriangleMesh.create_from_point_cloud_ball_pivoting(pc, o3d.utility.DoubleVector([sp, 1.7 * sp, 3 * sp]))
m.compute_vertex_normals()
o3d.io.write_triangle_mesh(out, m)
print("%s: %d vertices, %d triangles" % (out, len(m.vertices), len(m.triangles)))
