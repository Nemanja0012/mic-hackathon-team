import sys, numpy as np
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1])); sys.path.insert(0, str(Path(__file__).parent))
from scipy.spatial import cKDTree
from evalutil import truth_for
from mlm3.sem.score import s3_truth
s, gt = truth_for("S3-a", 3)
_, N = s3_truth(s, "S3-a")
P = np.load(sys.argv[1] if len(sys.argv) > 1 else "fused_v1.npy")
half = 1.0
m = (np.abs(gt[:, 0]) <= half) & (np.abs(gt[:, 1]) <= half)
gt, N = gt[m], N[m]
d, _ = cKDTree(P).query(gt)
tau = 0.015
nz = np.abs(N[:, 2])
for lo, hi, tag in ((0.9, 1.01, "top-facing (|nz|>0.9)"), (0.5, 0.9, "inclined"), (0.0, 0.5, "steep/side (|nz|<0.5)")):
    k = (nz >= lo) & (nz < hi)
    print("%-24s share of truth %.2f  recall %.3f" % (tag, k.mean(), np.mean(d[k] < tau)))
low = gt[:, 2] < 0.024
print("ground (z<0.024um)         share %.2f recall %.3f" % (low.mean(), np.mean(d[low] < tau)))
dd, _ = cKDTree(gt).query(P); print("precision", np.mean(dd < tau), "points above truth by >0.03:", np.mean(dd > 0.03))
