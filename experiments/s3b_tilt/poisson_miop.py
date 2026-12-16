"""Miop's surface step (Poisson, Open3D) on our fused S3-b points, with normals oriented towards the cameras that saw them.
usage: python poisson_miop.py DATA out.ply [depth] [density_quantile]"""
import sys, os, time
from pathlib import Path
import numpy as np
import open3d as o3d
sys.path.insert(0, str(Path(__file__).parent)); sys.path.insert(0, str(Path(__file__).resolve().parents[1])); sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "refs/miop/src"))
os.environ.setdefault("EDMORE", str(Path(__file__).resolve().parents[2] / "EDMORE"))
from cams import load_series
from fuse import fuse, load_depths
DATA = Path(__file__).parent / "data" / sys.argv[1]
out = sys.argv[2]; depth = int(sys.argv[3]) if len(sys.argv) > 3 else 9; q = float(sys.argv[4]) if len(sys.argv) > 4 else 0.05
meta, cams, imgs = load_series(DATA)
P, Dr = fuse(cams, load_depths(DATA, cams), meta["roi_size_um"] / 2 * 1.02, 2, 0.2, 0.06, return_dirs=True)
print(len(P), "points")
pcd = o3d.geometry.PointCloud(o3d.utility.Vector3dVector(P))
pcd.estimate_normals(search_param=o3d.geometry.KDTreeSearchParamHybrid(radius=0.4, max_nn=40))
N = np.asarray(pcd.normals); flip = (N * Dr).sum(1) < 0; N[flip] *= -1          # face the camera that saw the point
pcd.normals = o3d.utility.Vector3dVector(N)
t0 = time.time()
mesh, dens = o3d.geometry.TriangleMesh.create_from_point_cloud_poisson(pcd, depth=depth)   # as miop.PoissonSurfaceReconstruction
dens = np.asarray(dens)
mesh.remove_vertices_by_mask(dens < np.quantile(dens, q))                                    # drop the poorly supported skirt
print("Poisson depth %d: %d vertices, %d triangles, %.0f s" % (depth, len(mesh.vertices), len(mesh.triangles), time.time() - t0))
from mlm3 import edmore; edmore.setup()
from sem_twin import scene3d
scene3d.save_ply(out, np.asarray(mesh.vertices), faces=np.asarray(mesh.triangles))
