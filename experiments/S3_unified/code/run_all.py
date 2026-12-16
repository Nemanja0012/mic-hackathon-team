"""One reconstruction pipeline for every S3 sample. Every length is set from the sample's tolerance tau and region size
(both in meta.json), and the choice of shape model is made from the data alone:

  1. RoMa dense matches between neighbouring tilts -> triangulation with the exact stage cameras -> multi-pair vote fusion
  0. shape check: share of each view covered by detected circles; below 6 % (cubes, fractures) no sphere fit is run
  2. image sphere fit (circles in all views)   -> used if >= 8 spheres AND they explain >= 50 % of the cloud (3 tau)
  3. else cloud sphere fit (normal voting)     -> used to fill gaps if spheres explain >= 80 % of the cloud (1.5 tau)
  4. else the fused cloud as it is
then a triangle mesh. The practice truth is read only afterwards, to score and draw what was recovered.

usage: python run_all.py TASK [SEED] [DATA_DIR]      (default: seed 3 and the data folders in common.py)"""
from common import *
import sys, json, time
import numpy as np, open3d as o3d
from scipy.spatial import cKDTree
from fuse import fuse
from surface import surface, explained
from cloud_spheres import cloud_spheres
from image_spheres import image_spheres
from pipeline import reconstruct
from mlm3.sem.score import S3_TASKS

task = sys.argv[1]
seed = int(sys.argv[2]) if len(sys.argv) > 2 else 3
data = Path(sys.argv[3]) if len(sys.argv) > 3 else DATA[task]
meta = json.load(open(data / "meta.json"))
tau, roi = meta["tau_nm"] * 1e-3, meta["roi_size_um"]
out = HERE.parent / "results" / ("%s_seed%d" % (task, seed))
out.mkdir(parents=True, exist_ok=True)
t0 = time.time()
log = {"task": task, "seed": seed, "tau_um": tau, "roi_um": roi, "instrument_s": meta["total_clock_s"]}

M, rlog, P, sph, z0 = reconstruct(data)
log.update(rlog)
mode = log["mode"]
ei = (0.0, log.get("image_explains", 0.0))
print("%s seed %d: %s (circle cover %.3f | image spheres %s explain %.2f | cloud spheres %s explain %s)"
      % (task, seed, mode, log["circle_cover"], log["image_spheres"], ei[1], log.get("cloud_spheres", "-"), round(log.get("cloud_explains", 0), 2)), flush=True)

from mlm3 import edmore; edmore.setup()
from sem_twin import scene3d
scene3d.save_ply(str(out / "model.ply"), M)
np.save(out / "model.npy", M)
np.save(out / "cloud.npy", P)
if sph is not None:
    np.save(out / "spheres_xyzr.npy", sph)


def save_mesh(V, F, f):
    m = o3d.geometry.TriangleMesh(o3d.utility.Vector3dVector(V), o3d.utility.Vector3iVector(F))
    m.remove_unreferenced_vertices()
    m.compute_vertex_normals()
    o3d.io.write_triangle_mesh(str(f), m)
    return len(m.triangles)


# mesh: exact spheres (only faces on the visible model) when the model is made of spheres, ball pivoting otherwise
if mode == "image spheres":
    base = o3d.geometry.TriangleMesh.create_icosahedron(1.0).subdivide_loop(4)
    bv = np.asarray(base.vertices); bv /= np.linalg.norm(bv, axis=1)[:, None]
    bf = np.asarray(base.triangles)
    V, F, n = [], [], 0
    for x, y, z, R in sph:
        V.append(bv * R + [x, y, z]); F.append(bf + n); n += len(bv)
    g = np.arange(-roi / 2, roi / 2 + 0.2 * tau, 0.4 * tau); k = len(g)
    X, Y = np.meshgrid(g, g)
    V.append(np.column_stack([X.ravel(), Y.ravel(), np.full(k * k, z0)]))
    i = (np.arange(k - 1)[:, None] * k + np.arange(k - 1)).ravel() + n
    F.append(np.concatenate([np.column_stack([i, i + 1, i + k + 1]), np.column_stack([i, i + k + 1, i + k])]))
    V, F = np.concatenate(V), np.concatenate(F)
    d, _ = cKDTree(M).query(V[F].mean(1), workers=-1)
    ntri = save_mesh(V, F[d < 0.45 * tau], out / "mesh.ply")
else:
    pc = o3d.geometry.PointCloud(o3d.utility.Vector3dVector(M)).voxel_down_sample(0.4 * tau)
    pc.estimate_normals(o3d.geometry.KDTreeSearchParamHybrid(radius=3 * tau, max_nn=40))
    pc.orient_normals_towards_camera_location(np.array([0.0, 0.0, 50.0 * roi]))
    m = o3d.geometry.TriangleMesh.create_from_point_cloud_ball_pivoting(pc, o3d.utility.DoubleVector([0.6 * tau, 1.2 * tau, 2.4 * tau]))
    ntri = save_mesh(np.asarray(m.vertices), np.asarray(m.triangles), out / "mesh.ply")
log["mesh_triangles"], log["compute_s"] = ntri, round(time.time() - t0)

# ---- validation against the practice truth (read only here) ----
from mlm3.sem import open_session
from mlm3.sem.score import score_s3
s = open_session(task, seed, prefer="harness")
for name in ("model", "mesh"):
    r = score_s3(s, str(out / (name + ".ply")))
    log[name] = {k: (round(v, 4) if isinstance(v, float) else v) for k, v in r.items() if k in ("f_score", "precision", "recall", "score", "S3")}
    log[name]["score_formula"] = round(log[name]["f_score"] / (1 + meta["total_clock_s"] / 1800), 4)
json.dump(log, open(out / "scores.json", "w"), indent=1)
print("RUN", json.dumps({"task": task, "seed": seed, "mode": mode, "model": log["model"], "mesh": log["mesh"]}), flush=True)

import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
from evalutil import truth_for
rng = np.random.default_rng(0)
_, gt = truth_for(task, seed)
gt = gt[(np.abs(gt[:, 0]) <= roi / 2) & (np.abs(gt[:, 1]) <= roi / 2)]
g = gt[rng.choice(len(gt), min(len(gt), 90000), replace=False)]
ok = cKDTree(M).query(g)[0] < tau
show = M[rng.choice(len(M), min(len(M), 120000), replace=False)]
zr = np.ptp(gt[:, 2]) / roi
fig = plt.figure(figsize=(18, 8))
ax = fig.add_subplot(1, 2, 1, projection="3d")
ax.scatter(*show.T, c=show[:, 2], cmap="viridis", s=0.3, linewidths=0)
ax.set_title("%s model (%s), %d points" % (task, mode, len(M)))
ax2 = fig.add_subplot(1, 2, 2, projection="3d")
ax2.scatter(*g.T, c=np.where(ok, "#2a78d6", "#eb6834"), s=0.35, linewidths=0)
ax2.set_title("F %.3f: %.0f%% of the true surface within %g nm" % (log["model"]["f_score"], 100 * ok.mean(), tau * 1e3))
for a in (ax, ax2):
    a.view_init(55, 35); a.set_box_aspect((1, 1, max(min(zr, 1.0), 0.25))); a.set_xlabel("x (um)"); a.set_ylabel("y (um)")
fig.legend(handles=[Line2D([], [], marker="o", ls="", color="#2a78d6", label="recovered"), Line2D([], [], marker="o", ls="", color="#eb6834", label="missed")],
           loc="lower center", ncol=2, frameon=False)
plt.savefig(out / "model_and_coverage.png", dpi=110, bbox_inches="tight"); plt.close()

mm = o3d.io.read_triangle_mesh(str(out / "mesh.ply"))
if len(mm.triangles) > 90000:
    mm = mm.simplify_quadric_decimation(90000)
mm.compute_triangle_normals()
V, F, Nn = np.asarray(mm.vertices), np.asarray(mm.triangles), np.asarray(mm.triangle_normals)
light = np.clip(np.abs(Nn @ np.array([0.4, -0.3, 0.87])), 0.15, 1)
fig = plt.figure(figsize=(16, 8))
for j, (el, az) in enumerate(((60, 35), (25, -60))):
    a = fig.add_subplot(1, 2, j + 1, projection="3d")
    pcoll = a.plot_trisurf(V[:, 0], V[:, 1], V[:, 2], triangles=F, linewidth=0, antialiased=False, shade=False)
    pcoll.set_facecolor(plt.cm.Greys_r(0.25 + 0.7 * light))
    a.view_init(el, az); a.set_box_aspect((1, 1, max(min(zr, 1.0), 0.25))); a.set_axis_off()
fig.suptitle("%s mesh: %d triangles, F %.3f" % (task, log["mesh_triangles"], log["mesh"]["f_score"]))
plt.savefig(out / "mesh.png", dpi=110, bbox_inches="tight"); plt.close()
