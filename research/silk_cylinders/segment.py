"""Regions of the silk paper bounded by the bright fibre rims (white top-hat ridges), and robust per-region fits."""
import numpy as np
from scipy import ndimage as ndi


def rims(img, sigma=1.5, size=9, pct=85.0):
    import cv2
    g = cv2.GaussianBlur(np.asarray(img, np.float32), (0, 0), sigma)
    k = np.ones((size, size), np.uint8)
    th = g - cv2.dilate(cv2.erode(g, k), k)
    rim = th > np.percentile(th, pct)
    rim = ndi.binary_opening(rim, iterations=1)
    rim = ndi.binary_closing(rim, iterations=3) | rim
    return rim, th


def regions(rim, min_px=400):
    lab, n = ndi.label(~rim)
    sizes = ndi.sum(np.ones(lab.shape, np.float32), lab, np.arange(1, n + 1))
    keep = np.zeros(n + 1, bool); keep[1:] = sizes >= min_px
    lab = np.where(keep[lab], lab, 0)
    # relabel compactly
    u = np.unique(lab); u = u[u > 0]
    m = np.zeros(n + 1, np.int32); m[u] = np.arange(1, len(u) + 1)
    return m[lab], len(u)


def robust_planes(lab, n, val, w=None, iters=4, c=3.0):
    """Per-region plane val ~ a + b x + c y, iteratively reweighted (Tukey-like, scale from the median absolute
    residual). Returns (coef[n, 3], scale[n], count[n]). NaN values are ignored."""
    H, W = lab.shape
    Y, X = np.mgrid[0:H, 0:W].astype(np.float32)
    X = (X - W / 2) / W; Y = (Y - H / 2) / W
    ok = (lab > 0) & np.isfinite(val)
    L = lab[ok] - 1; x = X[ok]; y = Y[ok]; v = val[ok].astype(np.float64)
    wt = np.ones_like(v) if w is None else w[ok].astype(np.float64)
    coef = np.zeros((n, 3)); scale = np.full(n, np.inf); cnt = np.bincount(L, minlength=n).astype(float)
    # start: per-region median, flat
    med = np.zeros(n)
    order = np.argsort(L, kind="stable"); Ls = L[order]; vs = v[order]
    starts = np.searchsorted(Ls, np.arange(n + 1))
    for r in range(n):
        if starts[r + 1] > starts[r]:
            med[r] = np.median(vs[starts[r]:starts[r + 1]])
    coef[:, 0] = med
    for it in range(iters):
        res = v - (coef[L, 0] + coef[L, 1] * x + coef[L, 2] * y)
        ares = np.abs(res)
        # per-region scale: median absolute residual
        ar_s = ares[order]
        for r in range(n):
            if starts[r + 1] > starts[r]:
                scale[r] = max(np.median(ar_s[starts[r]:starts[r + 1]]) * 1.4826, 1e-3)
        u = res / (c * scale[L])
        ww = wt * np.where(np.abs(u) < 1, (1 - u * u) ** 2, 0.0)
        S = lambda a: np.bincount(L, weights=ww * a, minlength=n)
        s0, sx, sy, sxx, syy, sxy = S(np.ones_like(x)), S(x), S(y), S(x * x), S(y * y), S(x * y)
        sv, svx, svy = S(v), S(v * x), S(v * y)
        M = np.stack([np.stack([s0, sx, sy], -1), np.stack([sx, sxx, sxy], -1), np.stack([sy, sxy, syy], -1)], 1)
        M = M + np.eye(3)[None] * 1e-6 * np.maximum(s0, 1)[:, None, None]
        # small regions: flat only (regularise the slopes)
        M[:, 1, 1] += 1e-2 * s0; M[:, 2, 2] += 1e-2 * s0
        b = np.stack([sv, svx, svy], -1)
        good = s0 > 3
        coef[good] = np.linalg.solve(M[good], b[good][..., None])[..., 0]
    return coef, scale, cnt


def eval_planes(lab, coef):
    H, W = lab.shape
    Y, X = np.mgrid[0:H, 0:W].astype(np.float32)
    X = (X - W / 2) / W; Y = (Y - H / 2) / W
    c = np.vstack([np.zeros((1, 3)), coef])
    return c[lab, 0] + c[lab, 1] * X + c[lab, 2] * Y


def robust_fit(lab, n, val, min_valid=0.3, min_px=300):
    """Safer per-region fit: plane from robust_planes only where the region has enough valid values, else its median;
    every prediction clamped to the region's 2-98 % range of the valid values. Returns per-pixel heights and the
    per-region valid fraction."""
    H, W = lab.shape
    ok = (lab > 0) & np.isfinite(val)
    idx = np.arange(1, n + 1)
    tot = ndi.sum(np.ones(lab.shape, np.float32), lab, idx)
    nv = ndi.sum(ok.astype(np.float32), lab, idx)
    frac = nv / np.maximum(tot, 1)
    coef, scale, cnt = robust_planes(lab, n, val)
    L = lab[ok] - 1; v = val[ok]
    order = np.argsort(L, kind="stable"); Ls = L[order]; vs = v[order]
    st = np.searchsorted(Ls, np.arange(n + 1))
    lo = np.full(n, -np.inf); hi = np.full(n, np.inf); med = np.full(n, np.nan)
    for r in range(n):
        a = vs[st[r]:st[r + 1]]
        if len(a):
            lo[r], med[r], hi[r] = np.percentile(a, [2, 50, 98])
    flat = (frac < min_valid) | (nv < min_px)
    coef[flat, 0] = med[flat]; coef[flat, 1:] = 0
    h = eval_planes(lab, coef)
    lo_ = np.r_[-np.inf, lo][lab]; hi_ = np.r_[np.inf, hi][lab]
    h = np.clip(h, lo_, hi_)
    h[lab == 0] = np.nan
    bad = np.r_[True, ~np.isfinite(med)][lab]
    h[bad] = np.nan
    return h, frac


def offsets(r):
    return [(dy, dx) for dy in range(-r, r + 1) for dx in range(-r, r + 1) if dx * dx + dy * dy <= r * r]


def extend_to_upper(lab, level, r=6):
    """Rim pixels (lab 0) to the highest region (by level[label], level[0] unused) within r px."""
    hi = np.full(lab.shape, -np.inf); who = np.zeros_like(lab)
    lv = np.r_[-np.inf, level[1:]] if len(level) == lab.max() + 1 else np.r_[-np.inf, level]
    for dy, dx in offsets(r):
        L = np.roll(np.roll(lab, dy, 0), dx, 1)
        v = lv[L]
        upd = (lab == 0) & (v > hi)
        hi[upd] = v[upd]; who[upd] = L[upd]
    out = np.where(lab > 0, lab, who)
    if (out == 0).any():
        _, (iy, ix) = ndi.distance_transform_edt(out == 0, return_indices=True)
        out = out[iy, ix]
    return out


def edge_distance(ext, level, margin=1.0):
    """Distance (px) from each pixel to the nearest place where its region meets a lower one (its own rim)."""
    lv = np.r_[np.nan, level] if len(level) == ext.max() else level
    h = lv[ext]
    low = np.zeros(ext.shape, bool)
    for dy, dx in ((0, 1), (0, -1), (1, 0), (-1, 0)):
        hn = np.roll(np.roll(h, dy, 0), dx, 1)
        low |= hn < h - margin
    return ndi.distance_transform_edt(~low)


def cyl_profile(u_px, r_px):
    """Height above the rim of a cylinder of radius r at distance u from its rim (both px): sqrt(2 r u - u^2)."""
    u = np.minimum(u_px, r_px)
    return np.sqrt(np.maximum(2 * r_px * u - u * u, 0))


def band_to_upper(lab, level, rmax=14, width=14.0):
    """Rim pixels between two regions go to the higher one when the pixel lies within a band of the given width
    (distance to the nearest region + distance to the nearest other region <= width); otherwise to the nearest."""
    lv = np.r_[-np.inf, level] if len(level) == lab.max() else level
    offs = sorted(offsets(rmax), key=lambda o: o[0] ** 2 + o[1] ** 2)
    L1 = np.zeros_like(lab); d1 = np.full(lab.shape, np.inf, np.float32)
    L2 = np.zeros_like(lab); d2 = np.full(lab.shape, np.inf, np.float32)
    rim = lab == 0
    for dy, dx in offs:
        rho = np.float32(np.hypot(dy, dx))
        L = np.roll(np.roll(lab, dy, 0), dx, 1)
        has = rim & (L > 0)
        a = has & (L1 == 0)
        L1[a] = L[a]; d1[a] = rho
        b = has & (L1 > 0) & (L != L1) & (L2 == 0)
        L2[b] = L[b]; d2[b] = rho
    up = np.where(lv[L2] > lv[L1], L2, L1)
    pick = np.where((L2 > 0) & (d1 + d2 <= width), up, L1)
    out = np.where(rim, pick, lab)
    if (out == 0).any():
        _, (iy, ix) = ndi.distance_transform_edt(out == 0, return_indices=True)
        out = out[iy, ix]
    return out
