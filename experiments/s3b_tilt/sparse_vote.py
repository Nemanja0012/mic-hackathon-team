import sys, numpy as np, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
from cams import load_series
from sparse import sparse_cloud
from evalutil import truth_for, stats
D = Path(__file__).parent / "data/S3-b_seed3"
meta, cams, imgs = load_series(D)
s, gt = truth_for()
for ang, ratio, rp in ((20, 0.8, 0.7), (25, 0.85, 0.5), (35, 0.85, 0.5)):
    P, info = sparse_cloud(cams, imgs, max_angle=ang, ratio=ratio, reproj_px=rp, zlim=(-0.5, 10), half=meta["roi_size_um"]/2*1.05, verbose=False)
    # keep points confirmed by >=2 pairs inside a 0.15 um voxel
    key = np.floor(P / 0.15).astype(np.int64)
    u, inv, cnt = np.unique(key, axis=0, return_inverse=True, return_counts=True)
    inv = inv.ravel()
    Pk = P[cnt[inv] >= 2]
    print(ang, ratio, rp, "all", stats(P, gt, 0.15), "| voted", stats(Pk, gt, 0.15))
