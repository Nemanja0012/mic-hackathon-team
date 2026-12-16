"""Pictures of the models written by evaluate.py (SEM twin runs): model by height, recovered vs missed truth (with the
scorer's own alignment shift), shaded mesh, and a score summary.  usage: python render_eval.py EVAL_DIR SEED OUT_DIR"""
import sys, json
from pathlib import Path
import numpy as np, open3d as o3d
import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
from scipy.spatial import cKDTree
from common import *
from mlm3 import edmore; edmore.setup()
from sem_twin import scene3d
from mlm3.sem import open_session
from mlm3.sem.score import s3_truth, S3_TASKS

ev, seed, out = Path(sys.argv[1]), int(sys.argv[2]), Path(sys.argv[3])
out.mkdir(parents=True, exist_ok=True)
rng = np.random.default_rng(0)
summary = []
for t in ("S3-a", "S3-b", "S3-c", "S3-d"):
    f = ev / ("%s_seed%d.ply" % (t, seed))
    if not f.exists():
        continue
    r = json.load(open(ev / ("%s_results.json" % t)))["results"][0]
    tau, roi = S3_TASKS[t]["tau_nm"] * 1e-3, S3_TASKS[t]["roi_um"]
    V, F = scene3d.load_mesh(str(f))
    M = np.asarray(V, float) - np.asarray(r["offset_um"])               # the scorer's alignment
    gt, _ = s3_truth(open_session(t, seed, prefer="harness"), t)
    gt = gt[(np.abs(gt[:, 0]) <= roi / 2) & (np.abs(gt[:, 1]) <= roi / 2)]
    g = gt[rng.choice(len(gt), min(len(gt), 90000), replace=False)]
    ok = cKDTree(M).query(g, workers=-1)[0] < tau
    show = M[rng.choice(len(M), min(len(M), 120000), replace=False)]
    zr = max(min(np.ptp(gt[:, 2]) / roi, 1.0), 0.25)
    fig = plt.figure(figsize=(18, 8))
    ax = fig.add_subplot(1, 2, 1, projection="3d")
    ax.scatter(*show.T, c=show[:, 2], cmap="viridis", s=0.3, linewidths=0)
    ax.set_title("%s seed %d model, %d points (SEM twin, %.0f s)" % (t, seed, len(M), r["time_s"]))
    ax2 = fig.add_subplot(1, 2, 2, projection="3d")
    ax2.scatter(*g.T, c=np.where(ok, "#2a78d6", "#eb6834"), s=0.35, linewidths=0)
    ax2.set_title("F %.3f, score %.3f: %.0f%% of the true surface within %g nm" % (r["f_score"], r["score"], 100 * ok.mean(), tau * 1e3))
    for a in (ax, ax2):
        a.view_init(55, 35); a.set_box_aspect((1, 1, zr)); a.set_xlabel("x (um)"); a.set_ylabel("y (um)")
    fig.legend(handles=[Line2D([], [], marker="o", ls="", color="#2a78d6", label="recovered"),
                        Line2D([], [], marker="o", ls="", color="#eb6834", label="missed")], loc="lower center", ncol=2, frameon=False)
    plt.savefig(out / ("%s_model_and_coverage.png" % t), dpi=110, bbox_inches="tight"); plt.close()

    pc = o3d.geometry.PointCloud(o3d.utility.Vector3dVector(M)).voxel_down_sample(0.4 * tau)
    pc.estimate_normals(o3d.geometry.KDTreeSearchParamHybrid(radius=3 * tau, max_nn=40))
    pc.orient_normals_towards_camera_location(np.array([0.0, 0.0, 50.0 * roi]))
    m = o3d.geometry.TriangleMesh.create_from_point_cloud_ball_pivoting(pc, o3d.utility.DoubleVector([0.6 * tau, 1.2 * tau, 2.4 * tau]))
    o3d.io.write_triangle_mesh(str(out / ("%s_mesh.ply" % t)), m)
    if len(m.triangles) > 90000:
        m = m.simplify_quadric_decimation(90000)
    m.compute_triangle_normals()
    Vm, Fm, Nm = np.asarray(m.vertices), np.asarray(m.triangles), np.asarray(m.triangle_normals)
    light = np.clip(np.abs(Nm @ np.array([0.4, -0.3, 0.87])), 0.15, 1)
    fig = plt.figure(figsize=(16, 8))
    for j, (el, az) in enumerate(((60, 35), (25, -60))):
        a = fig.add_subplot(1, 2, j + 1, projection="3d")
        p = a.plot_trisurf(Vm[:, 0], Vm[:, 1], Vm[:, 2], triangles=Fm, linewidth=0, antialiased=False, shade=False)
        p.set_facecolor(plt.cm.Greys_r(0.25 + 0.7 * light))
        a.view_init(el, az); a.set_box_aspect((1, 1, zr)); a.set_axis_off()
    fig.suptitle("%s seed %d mesh (ball pivoting of the model), %d triangles" % (t, seed, len(Fm)))
    plt.savefig(out / ("%s_mesh.png" % t), dpi=110, bbox_inches="tight"); plt.close()
    summary.append((t, r["f_score"], r["time_s"], r["score"]))
    print(t, "done, recovered %.2f" % ok.mean(), flush=True)

fig, axs = plt.subplots(1, 3, figsize=(15, 4.5))
x = np.arange(len(summary))
for a, (i, lab, fmt) in zip(axs, ((1, "F-score", "%.3f"), (2, "instrument time (s)", "%.0f"), (3, "score = F / (1 + t / 1800 s)", "%.3f"))):
    v = [s[i] for s in summary]
    a.bar(x, v, 0.6, color="#2a78d6")
    for xi, vi in zip(x, v):
        a.text(xi, vi * 1.01, fmt % vi, ha="center", fontsize=9)
    a.set_xticks(x, [s[0] for s in summary]); a.set_title(lab); a.spines[["top", "right"]].set_visible(False)
    if i != 2:
        a.set_ylim(0, 1.05)
fig.suptitle("Seed %d on the SEM twin (organisers' evaluate.py, CPU)" % seed)
plt.tight_layout(); plt.savefig(out / "scores.png", dpi=120)
