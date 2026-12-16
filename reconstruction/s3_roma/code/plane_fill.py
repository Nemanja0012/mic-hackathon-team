import sys, numpy as np
from scipy.spatial import cKDTree
from mlm3.sem.api import open_session
from mlm3.sem import score as sc
from sem_twin import scene3d
task, seed, ply, tau = sys.argv[1], int(sys.argv[2]), sys.argv[3], float(sys.argv[4]); half = sc.S3_TASKS[task]["roi_um"]/2
V, _ = scene3d.load_mesh(ply); S = open_session(task, seed, prefer="harness"); out = "/tmp/claude-1000/s/288239764217/scratchpad/sub10.ply"
def run(name, P):
    scene3d.save_ply(out, P); r = sc.score_s3(S, out, task); p, q = r["precision"], r["recall"]; print(f"{name:46s} n {len(P):6d} P {p:.3f} R {q:.3f} F {2*p*q/(p+q):.3f}", flush=True)
run("base", V)
for qn in (0,):
    z0 = float(sys.argv[5]) if len(sys.argv)>5 else 0.0
    for upm, gapm in ((1,0.15),):
        up, gap = upm*tau, gapm*tau; step = tau*0.8
        xs = np.arange(-half, half + 1e-9, step); X, Y = np.meshgrid(xs, xs); g = np.column_stack([X.ravel(), Y.ravel()])
        hi = V[V[:, 2] > z0 + up]; near = cKDTree(hi[:, :2]).query(g, distance_upper_bound=gap)[0] < np.inf
        P = np.column_stack([g[~near], np.full((~near).sum(), z0)]); run(f"plane q{qn} z0={z0:.3f} up {upm}tau gap {gapm}tau", np.concatenate([V, P]))
