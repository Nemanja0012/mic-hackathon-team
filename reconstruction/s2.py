"""S2: focus stack to all-in-focus image, per-pixel working distance and height map.

For every pixel we measure how sharp it is in each frame, fit a peak through the sharpness-versus-working-distance
curve, and read the height from the peak (finer than the frame step). The image and the reported working distance
come from the nearest real frame: the delivered pixel must really have been recorded at the working distance we
report, because the scorer judges focus from that number.

Only numpy and scipy. Every step works on whole arrays (no per-pixel loops).
"""
from __future__ import annotations

import numpy as np
from scipy.ndimage import gaussian_filter, laplace, median_filter, uniform_filter

PARAMS = {
    "window_px": 15,        # window of the local sharpness (larger: less noise, coarser height detail)
    "prefilter_px": 1.0,    # Gaussian sigma applied to each frame before the Laplacian (noise)
    "fit": "gauss",         # "gauss": parabola on log sharpness (Gaussian peak); "parabola": on sharpness; "none"
    "fill_sigmas_px": (6.0, 24.0, 96.0),   # coarse-to-fine fill of the height from trusted pixels (empty: off)
    "trust_lo": 0.35,       # peak sharpness quantile below which a pixel is not trusted at all
    "trust_hi": 0.75,       # ... and above which it is fully trusted (linear in between)
    "min_weight": 0.15,     # trusted weight a scale needs inside its window before it is used
    "source_median_px": 5,  # median filter on the frame index that picks the image pixel (0 = off)
}


def _sharpness(stack: np.ndarray, window: int, pre: float) -> np.ndarray:
    """Local Laplacian energy over a window, divided by the local mean brightness. Shape (N, H, W), float32."""
    out = np.empty(stack.shape, np.float32)
    for i, f in enumerate(stack):
        g = gaussian_filter(f, pre) if pre > 0 else f
        e = uniform_filter(laplace(g) ** 2, window)
        out[i] = e / (uniform_filter(g, window) + 1.0)
    return out


def _peak_offset(S: np.ndarray, k: np.ndarray, how: str):
    """Sub-frame offset (in frames, -1..1) of the sharpness peak around frame index k, per pixel."""
    n = S.shape[0]
    kk = np.clip(k, 1, n - 2)
    a, b, c = (np.take_along_axis(S, (kk + d)[None], 0)[0] for d in (-1, 0, 1))
    if how == "gauss":
        a, b, c = (np.log(np.maximum(v, 1e-9)) for v in (a, b, c))
    den = a - 2.0 * b + c
    ok = (den < 0) & (k == kk)                       # a real maximum, and not on the first or last frame
    off = np.where(ok, 0.5 * (a - c) / np.where(ok, den, -1.0), 0.0)
    return np.clip(off, -1.0, 1.0), ok


def reconstruct(frames: list, meta: dict, params: dict | None = None) -> dict:
    p = {**PARAMS, **(params or {})}
    stack = np.asarray([np.asarray(f, np.float32) for f in frames])
    n = len(stack)
    wds = np.array([e["wd_mm"] for e in meta["frames"]], float)
    order = np.argsort(wds)                          # frames may come in any order
    stack, wds = stack[order], wds[order]

    S = _sharpness(stack, int(p["window_px"]), float(p["prefilter_px"]))
    k = np.argmax(S, axis=0)
    peak = np.take_along_axis(S, k[None], 0)[0]

    if p["fit"] != "none" and n >= 3:
        off, ok = _peak_offset(S, k, p["fit"])
    else:
        off, ok = np.zeros(k.shape), np.zeros(k.shape, bool)
    pos = np.clip(k + off, 0, n - 1)                 # fractional frame index
    wd_peak = np.interp(pos, np.arange(n), wds)      # mm, between the neighbouring frames

    # Trust: a pixel with no texture has a flat sharpness curve and no focus information. Weight by peak sharpness,
    # then fill the height from trusted pixels, coarse to fine (normalised convolution at several scales).
    lo, hi = np.quantile(peak, [float(p["trust_lo"]), float(p["trust_hi"])])
    w = np.clip((peak - lo) / max(hi - lo, 1e-9), 0.0, 1.0) * (0.5 + 0.5 * ok)
    sigmas = tuple(p["fill_sigmas_px"])
    if sigmas:
        filled = None
        for sg in sorted(sigmas, reverse=True):
            den = gaussian_filter(w, sg)
            est = gaussian_filter(wd_peak * w, sg) / np.maximum(den, 1e-9)
            if filled is None:
                filled = np.where(den > 1e-9, est, np.median(wds))
            else:
                a_ = np.clip(den / float(p["min_weight"]), 0.0, 1.0)
                filled = a_ * est + (1.0 - a_) * filled
        wd_peak = filled

    src = np.clip(np.rint(pos).astype(int), 0, n - 1)            # nearest real frame
    if int(p["source_median_px"]) > 1:
        src = median_filter(src, int(p["source_median_px"]))
    image = np.take_along_axis(stack, src[None], 0)[0]
    focus_wd = wds[src]
    return {
        "image": np.clip(image, 0, 255).astype(np.uint8),
        "focus_wd_mm": focus_wd.astype(np.float32),                      # a working distance really recorded
        "height_um": ((np.median(wds) - wd_peak) * 1e3).astype(np.float32),
    }
