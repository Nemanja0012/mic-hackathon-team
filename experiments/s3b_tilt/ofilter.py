import sys, numpy as np
from scipy.spatial import cKDTree
P = np.load(sys.argv[1]); r = float(sys.argv[3]); k = int(sys.argv[4])
t = cKDTree(P); n = np.array([len(x) for x in t.query_ball_point(P, r, workers=-1)])
Q = P[n >= k]; np.save(sys.argv[2] + ".npy", Q)
with open(sys.argv[2] + ".ply", "w") as f:
    f.write("ply\nformat ascii 1.0\nelement vertex %d\nproperty float x\nproperty float y\nproperty float z\nend_header\n" % len(Q))
    np.savetxt(f, Q, fmt="%.4f")
print(len(P), "->", len(Q))
