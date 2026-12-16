import sys, numpy as np
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
from evalutil import truth_for, stats
P = np.load(Path(__file__).parent / "data/S3-b_seed3/sparse_points.npy")
s, gt = truth_for()
print("truth points", len(gt), "z range", gt[:,2].min(), gt[:,2].max())
print("sparse", stats(P, gt, 0.15))
