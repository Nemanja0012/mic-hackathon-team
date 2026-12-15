"""S2: focus stack to all-in-focus image, per-pixel working distance and height map.

The method is Petar's (reconstruction/s2_depth_from_focus.py, PR #13), moved behind the contract of INTERFACES.md:

  1. Focus energy per frame: difference of Gaussians (sigma, 2 sigma), squared, averaged over a window.
  2. Per pixel, the best frame, refined to a sub-frame height by a Gaussian (log-parabola) fit through 3 values.
  3. Confidence = peak energy / the pixel's 10th percentile energy over the frames.
  4. Height map smoothed by a confidence-weighted, image-guided least-squares fit at 1/ds resolution. Pixels
     without texture (the tops of smooth balls) have no focus information and are filled from their neighbours,
     without smoothing across edges of the image.

One change from the script: the image and the reported working distance come from the nearest real frame to the
smoothed height. A pixel must really have been recorded at the working distance we report, because the scorer
judges focus from that number. The height map itself is not restricted to frame values.

Needs numpy and scipy only. Everything works on whole arrays.
"""
from __future__ import annotations

import numpy as np
import scipy.sparse as sp
import scipy.sparse.linalg as spl
from scipy.ndimage import gaussian_filter, uniform_filter

PARAMS = {
    "window_px": 15,        # window of the focus energy
    "dog_sigma_px": 1.0,    # band-pass: Gaussian(sigma) minus Gaussian(2 sigma)
    "smooth": True,         # edge-aware smoothing of the height map
    "lam": 20.0,            # smoothing strength
    "sigma_i": 50.0,        # image edges (grey levels) that stop the smoothing
    "ds": 4,                # the smoothing is solved at 1/ds resolution
    "conf_pow": 1.0,        # weight = confidence ** conf_pow
    "conf_clip": 4.0,       # confidence, relative to its median, is clipped here
}


def _focus_energy(stack: np.ndarray, sigma: float, window: int) -> np.ndarray:
    E = np.empty(stack.shape, np.float32)
    for i, f in enumerate(stack):
        bp = gaussian_filter(f, sigma) - gaussian_filter(f, 2.0 * sigma)
        E[i] = uniform_filter(bp * bp, window)
    return E


def _peak_index(E: np.ndarray):
    """Fractional frame index of the focus peak per pixel (Gaussian fit through 3 values), and the best frame."""
    n = E.shape[0]
    k = E.argmax(0)
    kc = np.clip(k, 1, n - 2) if n >= 3 else k
    if n < 3:
        return k.astype(np.float64), k
    a, b, c = (np.log(np.take_along_axis(E, (kc + d)[None], 0)[0] + 1e-6) for d in (-1, 0, 1))
    den = a - 2.0 * b + c
    ok = den < -1e-9
    off = np.where(ok, 0.5 * (a - c) / np.where(ok, den, 1.0), 0.0)
    return kc + np.clip(off, -1.0, 1.0), k                     # at the first or last frame: fit on the 3 nearest


def _down(a: np.ndarray, ds: int) -> np.ndarray:
    h, w = a.shape[0] // ds, a.shape[1] // ds
    return a[:h * ds, :w * ds].reshape(h, ds, w, ds).mean((1, 3))


def _resize_linear(a: np.ndarray, H: int, W: int) -> np.ndarray:
    """Bilinear resize to (H, W), pixel centres aligned (as OpenCV does)."""
    h, w = a.shape
    ys = np.clip((np.arange(H) + 0.5) * h / H - 0.5, 0, h - 1)
    xs = np.clip((np.arange(W) + 0.5) * w / W - 0.5, 0, w - 1)
    y0 = np.floor(ys).astype(int); y1 = np.minimum(y0 + 1, h - 1); fy = (ys - y0)[:, None]
    x0 = np.floor(xs).astype(int); x1 = np.minimum(x0 + 1, w - 1); fx = (xs - x0)[None, :]
    top = a[y0][:, x0] * (1 - fx) + a[y0][:, x1] * fx
    bot = a[y1][:, x0] * (1 - fx) + a[y1][:, x1] * fx
    return top * (1 - fy) + bot * fy


def smooth_edge(h, conf, guide, lam, sigma_i, ds, conf_pow, conf_clip):
    """Minimise  sum c (x - h)^2 + lam * sum w_ij (x_i - x_j)^2,  w_ij = exp(-(guide_i - guide_j)^2 / sigma_i^2),
    solved at 1/ds resolution and interpolated back."""
    H, W = h.shape
    hh, ww = H // ds, W // ds
    if hh < 2 or ww < 2:
        return h
    h_, c_, g_ = (_down(a.astype(np.float64), ds) for a in (h, conf, guide))
    c_ = np.clip(c_ / (np.median(c_) + 1e-9), 0, conf_clip) ** conf_pow + 1e-3
    n = hh * ww
    idx = np.arange(n).reshape(hh, ww)
    rows, cols, vals = [], [], []
    for dy, dx in ((0, 1), (1, 0)):
        a = idx[:hh - dy, :ww - dx].ravel()
        b = idx[dy:, dx:].ravel()
        d = (g_[:hh - dy, :ww - dx] - g_[dy:, dx:]).ravel()
        w = lam * np.exp(-(d / sigma_i) ** 2)
        rows += [a, b, a, b]; cols += [a, b, b, a]; vals += [w, w, -w, -w]
    L = sp.coo_matrix((np.concatenate(vals), (np.concatenate(rows), np.concatenate(cols))), shape=(n, n)).tocsr()
    x = spl.spsolve((L + sp.diags(c_.ravel())).tocsc(), (c_ * h_).ravel()).reshape(hh, ww)
    return _resize_linear(x, H, W)


def reconstruct(frames: list, meta: dict, params: dict | None = None) -> dict:
    p = {**PARAMS, **(params or {})}
    stack = np.asarray([np.asarray(f, np.float32) for f in frames])
    n = len(stack)
    wds = np.array([e["wd_mm"] for e in meta["frames"]], float)
    order = np.argsort(wds)                                  # ascending WD = descending height; any input order
    stack, wds = stack[order], wds[order]
    wd_ref = float(wds.max())

    E = _focus_energy(stack, float(p["dog_sigma_px"]), int(p["window_px"]))
    pos, k = _peak_index(E)
    height = (wd_ref - np.interp(pos, np.arange(n), wds)) * 1e3            # um, relative
    conf = E.max(0) / (np.percentile(E, 10, axis=0) + 1e-6)
    if p["smooth"]:
        guide = gaussian_filter(np.take_along_axis(stack, k[None], 0)[0], 1.5)
        height = smooth_edge(height, conf, guide, float(p["lam"]), float(p["sigma_i"]), int(p["ds"]),
                             float(p["conf_pow"]), float(p["conf_clip"]))

    # the image and the reported WD: the real frame whose focus height is nearest to the height at that pixel
    frame_h = (wd_ref - wds) * 1e3
    src = np.abs(height[None] - frame_h[:, None, None]).argmin(0) if n <= 32 else \
        np.clip(np.rint(np.interp(height, frame_h[::-1], np.arange(n)[::-1])).astype(int), 0, n - 1)
    image = np.take_along_axis(stack, src[None], 0)[0]
    return {
        "image": np.clip(image, 0, 255).astype(np.uint8),
        "focus_wd_mm": wds[src].astype(np.float32),                      # a working distance really recorded
        "height_um": height.astype(np.float32),
    }
