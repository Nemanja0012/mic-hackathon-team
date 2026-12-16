"""Dense stage: plane-sweep multi-view stereo with the known scaled-orthographic cameras.

For a reference view and a height z in the region frame, the reference pixel grid maps to every other view by one
affine map (the cameras are affine), so each neighbour is warped onto the reference with cv2.warpAffine and compared
by local zero-mean normalised cross-correlation. The score of a z is the mean of the best half of the neighbours
(occlusion robust); the depth of a pixel is the best z (parabolic sub-step). Depth maps from all reference views are
fused with a multi-view consistency check into a point cloud in um (region frame)."""
import sys, time
from pathlib import Path
import numpy as np
import cv2

sys.path.insert(0, str(Path(__file__).parent))
from cams import load_series
from sparse import view_angle


def prep(im, sigma=12):
    """Remove the slowly varying brightness (view-dependent shading), keep texture and edges."""
    f = im.astype(np.float32)
    lo = cv2.GaussianBlur(f, (0, 0), sigma)
    hp = f - lo
    sd = np.sqrt(cv2.GaussianBlur(hp * hp, (0, 0), sigma)) + 3.0
    return hp / sd


def zncc_stack(ref, wimgs, masks, win):
    """Local ZNCC of ref against each warped image. ref, wimgs: float32 (H,W). Returns (n,H,W) and validity."""
    k = (win, win)
    mr = cv2.boxFilter(ref, -1, k)
    vr = cv2.boxFilter(ref * ref, -1, k) - mr * mr
    out = np.empty((len(wimgs),) + ref.shape, np.float32)
    for n, (w, m) in enumerate(zip(wimgs, masks)):
        mw = cv2.boxFilter(w, -1, k)
        vw = cv2.boxFilter(w * w, -1, k) - mw * mw
        cov = cv2.boxFilter(ref * w, -1, k) - mr * mw
        c = cov / np.sqrt(np.maximum(vr * vw, 1e-6))
        mm = cv2.boxFilter(m, -1, k)             # fraction of the window that is inside the neighbour
        out[n] = np.where(mm > 0.99, c, -1.0)
    return out


def depth_map(cams, pre, i, zs, nbr, win=7, top=0.5):
    ci = cams[i]
    H, W = ci.shape
    Ai = ci.K[:2, :2]; Aiinv = np.linalg.inv(Ai)
    best = np.full((H, W), -2.0, np.float32); bi = np.zeros((H, W), np.int32)
    sc = np.empty((len(zs), H, W), np.float32)
    ones = np.ones((H, W), np.float32)
    for zi, z in enumerate(zs):
        wimgs, masks = [], []
        for j in nbr:
            cj = cams[j]
            Mj = cj.K[:2, :2] @ Aiinv
            # dst (ref pixel p) -> src (neighbour pixel) = Mj (p - (Ki[:,2] z + ki)) + Kj[:,2] z + kj
            t = cj.K[:2, 2] * z + cj.k[:2] - Mj @ (ci.K[:2, 2] * z + ci.k[:2])
            M = np.hstack([Mj, t[:, None]]).astype(np.float64)
            wimgs.append(cv2.warpAffine(pre[j], M, (W, H), flags=cv2.INTER_LINEAR | cv2.WARP_INVERSE_MAP,
                                        borderMode=cv2.BORDER_CONSTANT, borderValue=0))
            masks.append(cv2.warpAffine(ones, M, (W, H), flags=cv2.INTER_NEAREST | cv2.WARP_INVERSE_MAP,
                                        borderMode=cv2.BORDER_CONSTANT, borderValue=0))
        c = zncc_stack(pre[i], wimgs, masks, win)
        c.sort(0)
        kk = max(1, int(round(len(nbr) * top)))
        sc[zi] = c[-kk:].mean(0)                  # mean of the best neighbours
    zi = sc.argmax(0)
    conf = np.take_along_axis(sc, zi[None], 0)[0]
    a = np.take_along_axis(sc, np.clip(zi - 1, 0, len(zs) - 1)[None], 0)[0]
    b = conf
    c_ = np.take_along_axis(sc, np.clip(zi + 1, 0, len(zs) - 1)[None], 0)[0]
    den = a - 2 * b + c_
    off = np.where(np.abs(den) > 1e-6, 0.5 * (a - c_) / den, 0.0)
    off = np.clip(off, -1, 1) * ((zi > 0) & (zi < len(zs) - 1))
    dz = zs[1] - zs[0]
    return zs[0] + (zi + off) * dz, conf, sc


def region_points(ci, z):
    """(H,W) heights z -> region points (H,W,3): pixel + height -> x, y."""
    H, W = ci.shape
    cc, rr = np.meshgrid(np.arange(W, dtype=np.float64), np.arange(H, dtype=np.float64))
    Ai = np.linalg.inv(ci.K[:2, :2])
    rhs = np.stack([cc - ci.k[0] - ci.K[0, 2] * z, rr - ci.k[1] - ci.K[1, 2] * z], -1)
    xy = rhs @ Ai.T
    return np.concatenate([xy, np.asarray(z, float)[..., None]], -1)


def neighbours(cams, i, max_angle=35.0, min_angle=2.0, max_n=8):
    cand = [(view_angle(cams[i], cams[j]), j) for j in range(len(cams)) if j != i]
    cand = [(a, j) for a, j in cand if min_angle < a <= max_angle]
    cand.sort()
    return [j for a, j in cand[:max_n]]


# ------------------------------------------------------------------------------------------------ SGM on the cost volume
import numba as nb


@nb.njit(cache=True)
def _sgm_dir(C, P1, P2m, dy, dx, out):
    D, H, W = C.shape
    ys = range(H) if dy >= 0 else range(H - 1, -1, -1)
    xs = range(W) if dx >= 0 else range(W - 1, -1, -1)
    for y in ys:
        for x in xs:
            py, px = y - dy, x - dx
            if py < 0 or py >= H or px < 0 or px >= W:
                for d in range(D):
                    out[d, y, x] += C[d, y, x]
                continue
            # previous aggregated costs are in tmp (stored in out_dir): use C-aggregated array stored separately
    return


@nb.njit(cache=True)
def _sgm_path(C, Lr, P1, P2map, dy, dx):
    """Aggregate along direction (dy, dx) into Lr (D,H,W)."""
    D, H, W = C.shape
    y0, y1, ys = (0, H, 1) if dy >= 0 else (H - 1, -1, -1)
    x0, x1, xs = (0, W, 1) if dx >= 0 else (W - 1, -1, -1)
    for y in range(y0, y1, ys):
        for x in range(x0, x1, xs):
            py, px = y - dy, x - dx
            if py < 0 or py >= H or px < 0 or px >= W:
                for d in range(D):
                    Lr[d, y, x] = C[d, y, x]
            else:
                mn = 1e9
                for d in range(D):
                    if Lr[d, py, px] < mn:
                        mn = Lr[d, py, px]
                p2 = P2map[y, x]
                for d in range(D):
                    best = Lr[d, py, px]
                    if d > 0:
                        v = Lr[d - 1, py, px] + P1
                        if v < best: best = v
                    if d < D - 1:
                        v = Lr[d + 1, py, px] + P1
                        if v < best: best = v
                    v = mn + p2
                    if v < best: best = v
                    Lr[d, y, x] = C[d, y, x] + best - mn


def sgm(sc, ref_img, P1=0.04, P2=0.25, g0=20.0, dirs=((0, 1), (0, -1), (1, 0), (-1, 0), (1, 1), (-1, -1), (1, -1), (-1, 1))):
    """sc: (D,H,W) similarity in [-1,1]. Returns the winning slice index (H,W) and its aggregated cost."""
    C = (1.0 - sc).astype(np.float32)
    gx = cv2.Sobel(ref_img.astype(np.float32), cv2.CV_32F, 1, 0, ksize=3)
    gy = cv2.Sobel(ref_img.astype(np.float32), cv2.CV_32F, 0, 1, ksize=3)
    g = cv2.GaussianBlur(np.hypot(gx, gy), (0, 0), 1.0)
    P2map = (P2 / (1.0 + g / g0)).astype(np.float32)
    P2map = np.maximum(P2map, 1.5 * P1)
    S = np.zeros_like(C)
    Lr = np.empty_like(C)
    for dy, dx in dirs:
        _sgm_path(C, Lr, np.float32(P1), P2map, dy, dx)
        S += Lr
    return S.argmin(0), S
