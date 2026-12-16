"""Volumetric fusion of per-view depth maps into a truncated signed-distance volume (the SDF initialisation that NFH-SEM
gets from multi-view depth maps), then marching cubes -> a closed triangle mesh with the cube sides.

Orthographic cameras: a voxel X has pixel (col,row) and depth h (towards the gun) = K X + k. A view's depth map gives
the surface depth h_s at that pixel. d = h_vox - h_s > 0: the voxel is in front of the surface (free space), d < 0:
behind it. Voxels more than `trunc` behind the surface are not updated (the view cannot see there)."""
import sys, os, time
from pathlib import Path
import numpy as np
import cv2

sys.path.insert(0, str(Path(__file__).parent)); sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault("EDMORE", str(Path(__file__).resolve().parents[2] / "EDMORE"))
from cams import load_series
from mvs import region_points


def surface_depth(ci, z):
    X = region_points(ci, z)
    return (X @ ci.K[2] + ci.k[2]).astype(np.float32)


def integrate(cams, depths, half, zr=(-0.5, 9.5), vs=0.075, trunc=0.4, min_sim=0.15, wpow=1.0, views=None):
    xs = np.arange(-half, half + 1e-9, vs, dtype=np.float32)
    zs = np.arange(zr[0], zr[1] + 1e-9, vs, dtype=np.float32)
    nx, nz = len(xs), len(zs)
    XX, YY = np.meshgrid(xs, xs, indexing="ij")
    S = np.zeros((nx, nx, nz), np.float32); W = np.zeros_like(S)
    for i, ci in enumerate(cams):
        d = depths[i]
        if d is None or (views is not None and i not in views):
            continue
        hs = surface_depth(ci, d["z"])
        w_img = np.clip(d["sim"], 0, 1) ** wpow
        w_img[d["sim"] < min_sim] = 0
        H, Wd = ci.shape
        for k, z in enumerate(zs):
            col = (XX * ci.K[0, 0] + YY * ci.K[0, 1] + z * ci.K[0, 2] + ci.k[0]).astype(np.float32)
            row = (XX * ci.K[1, 0] + YY * ci.K[1, 1] + z * ci.K[1, 2] + ci.k[1]).astype(np.float32)
            hv = XX * ci.K[2, 0] + YY * ci.K[2, 1] + z * ci.K[2, 2] + ci.k[2]
            inb = (col >= 0) & (col <= Wd - 1) & (row >= 0) & (row <= H - 1)
            h_s = cv2.remap(hs, col, row, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
            w = cv2.remap(w_img, col, row, cv2.INTER_NEAREST, borderMode=cv2.BORDER_REPLICATE)
            dd = hv - h_s
            upd = inb & (dd > -trunc) & (w > 0)
            sdf = np.clip(dd, -trunc, trunc) / trunc
            S[..., k] += np.where(upd, w * sdf, 0)
            W[..., k] += np.where(upd, w, 0)
    return xs, zs, S, W


def mesh_from(xs, zs, S, W, min_w=0.6):
    from skimage.measure import marching_cubes
    D = np.where(W > 1e-6, S / np.maximum(W, 1e-6), 1.0)
    mask = W >= min_w
    vs = xs[1] - xs[0]
    D = np.pad(D, ((1, 1), (1, 1), (0, 0)), constant_values=1.0)     # close the volume at the sides
    mask = np.pad(mask, ((1, 1), (1, 1), (0, 0)), constant_values=False)
    V, F, _, _ = marching_cubes(D, level=0.0, mask=mask, spacing=(vs, vs, vs), allow_degenerate=False)
    V = V + np.array([xs[0] - vs, xs[0] - vs, zs[0]])
    return V, F


if __name__ == "__main__":
    DATA = Path(__file__).parent / "data" / sys.argv[1]
    out = sys.argv[2]
    trunc = float(sys.argv[3]) if len(sys.argv) > 3 else 0.4
    min_w = float(sys.argv[4]) if len(sys.argv) > 4 else 0.6
    min_sim = float(sys.argv[5]) if len(sys.argv) > 5 else 0.15
    meta, cams, imgs = load_series(DATA)
    depths = [np.load(DATA / "depth" / (c.name + ".npz")) if (DATA / "depth" / (c.name + ".npz")).is_file() else None for c in cams]
    t0 = time.time()
    half = meta["roi_size_um"] / 2 * 1.04
    xs, zs, S, W = integrate(cams, depths, half, trunc=trunc, min_sim=min_sim)
    print("integrated %.0f s, volume %s" % (time.time() - t0, S.shape), flush=True)
    V, F = mesh_from(xs, zs, S, W, min_w)
    print("mesh %d vertices, %d faces, %.0f s" % (len(V), len(F), time.time() - t0))
    from mlm3 import edmore; edmore.setup()
    from sem_twin import scene3d
    scene3d.save_ply(out, V, faces=F)
