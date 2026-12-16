"""Fuse the per-view depth maps into one point cloud (um, region frame) with a multi-view consistency check.
usage: python fuse.py DATA_FOLDER out.ply [min_support] [tol_um] [voxel_um]"""
import sys, os, time
from pathlib import Path
import numpy as np
import cv2

sys.path.insert(0, str(Path(__file__).parent)); sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault("EDMORE", str(Path(__file__).resolve().parents[2] / "EDMORE"))
from cams import load_series
from mvs import region_points
from sparse import view_angle


def load_depths(DATA, cams):
    out = []
    for c in cams:
        f = DATA / "depth" / (c.name + ".npz")
        out.append(np.load(f) if f.is_file() else None)
    return out


def fuse(cams, depths, half, min_support=2, tol=0.2, voxel=0.05, min_sim=0.0, max_angle=35.0, zmax=9.4, zmin=-0.4, return_dirs=False):
    pts = []; dirs = []
    for i, ci in enumerate(cams):
        d = depths[i]
        if d is None:
            continue
        z, sim = d["z"], d["sim"]
        X = region_points(ci, z)                                   # (H,W,3)
        ok = (sim > min_sim) & (z > zmin) & (z < zmax) & (np.abs(X[..., 0]) <= half) & (np.abs(X[..., 1]) <= half)
        sup = np.zeros(z.shape, np.int32)
        for j, cj in enumerate(cams):
            dj = depths[j]
            if j == i or dj is None or view_angle(ci, cj) > max_angle:
                continue
            col, row, h = cj.project(X)
            zj = cv2.remap(dj["z"], col.astype(np.float32), row.astype(np.float32), cv2.INTER_NEAREST, borderMode=cv2.BORDER_CONSTANT, borderValue=-99)
            Xj = region_points(cj, dj["z"])
            hj_map = (Xj @ cj.K[2] + cj.k[2]).astype(np.float32)   # depth (h) of cj's own surface at every pixel
            hj = cv2.remap(hj_map, col.astype(np.float32), row.astype(np.float32), cv2.INTER_NEAREST, borderMode=cv2.BORDER_CONSTANT, borderValue=-1e9)
            inb = (col >= 0) & (col <= cj.shape[1] - 1) & (row >= 0) & (row <= cj.shape[0] - 1) & (zj > -90)
            sup += (inb & (np.abs(hj - h) < tol)).astype(np.int32)
        keep = ok & (sup >= min_support)
        pts.append(X[keep]); dirs.append(np.tile(ci.dir / np.linalg.norm(ci.dir), (int(keep.sum()), 1)))
    P = np.concatenate(pts); Dr = np.concatenate(dirs)
    if voxel:
        key = np.floor(P / voxel).astype(np.int64)
        _, idx = np.unique(key, axis=0, return_index=True)
        P = P[idx]; Dr = Dr[idx]
    return (P, Dr) if return_dirs else P


if __name__ == "__main__":
    DATA = Path(__file__).parent / "data" / sys.argv[1]
    out = sys.argv[2]
    ms = int(sys.argv[3]) if len(sys.argv) > 3 else 2
    tol = float(sys.argv[4]) if len(sys.argv) > 4 else 0.2
    vox = float(sys.argv[5]) if len(sys.argv) > 5 else 0.05
    meta, cams, imgs = load_series(DATA)
    depths = load_depths(DATA, cams)
    t0 = time.time()
    P = fuse(cams, depths, meta["roi_size_um"] / 2 * 1.02, ms, tol, vox)
    print("%d points, %.0f s" % (len(P), time.time() - t0))
    from mlm3 import edmore; edmore.setup()
    from sem_twin import scene3d
    scene3d.save_ply(out, P)
    np.save(Path(out).with_suffix(".npy"), P)
