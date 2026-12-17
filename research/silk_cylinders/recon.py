"""Silk paper height maps: depth from focus on a large-aperture stack, then a cylinder model per fibre region.

Classical image processing only. The twin's paper (EDMORE sem_twin/paper.py, public) is a union of cylinders
(silk filaments, radius 4-6 um) over flat tape: the height across a fibre is z_axis + sqrt(2 r u - u^2), u the
distance from the fibre's own rim (u <= r), and z_axis changes slowly along the fibre.

    F = focus_volume(stack)                     # focus energy per frame, per pixel (downsampled)
    h0, conf = dff(F, heights_um)               # per-pixel height from the focus peak, and its confidence
    h = cylinder_refine(h0, conf, img, ...)     # regions bounded by rims, cylinder profile, robust plane per region
"""
import numpy as np
from scipy import ndimage as ndi


def _ds(a, f):
    if f == 1:
        return a.astype(np.float32)
    H, W = a.shape[-2] // f * f, a.shape[-1] // f * f
    a = a[..., :H, :W].astype(np.float32)
    return a.reshape(a.shape[:-2] + (H // f, f, W // f, f)).mean((-3, -1))


def focus_volume(stack, s1=1.0, s2=3.0, win=7, ds=2):
    """Band-pass (difference of Gaussians) energy, averaged over win x win, per frame; downsampled by ds."""
    out = []
    for f in stack:
        g = _ds(f, ds)
        bp = ndi.gaussian_filter(g, s1) - ndi.gaussian_filter(g, s2)
        e = ndi.uniform_filter(bp * bp, win)
        m = ndi.uniform_filter(g, win) + 4.0
        out.append(e / m)                       # normalised by brightness (rims and pores differ in brightness)
    return np.array(out, np.float32)


def dff(F, hs):
    """Height at the focus peak (three-point Gaussian fit on the log energy) and a confidence (peak contrast)."""
    hs = np.asarray(hs, float)
    k = F.argmax(0)
    K = len(hs)
    kc = np.clip(k, 1, K - 2)
    lf = np.log(F + 1e-6)
    a, b, c = (np.take_along_axis(lf, (kc + d)[None], 0)[0] for d in (-1, 0, 1))
    den = a - 2 * b + c
    off = np.where(den < -1e-6, 0.5 * (a - c) / den, 0.0)
    off = np.clip(off, -1, 1)
    step = np.gradient(hs)
    h = np.interp(kc + off, np.arange(K), hs)
    h = np.where((k == 0) | (k == K - 1), hs[k], h)
    med = np.median(F, 0)
    conf = np.log(F.max(0) + 1e-6) - np.log(med + 1e-6)
    return h.astype(np.float32), conf.astype(np.float32)


def up(a, f, shape):
    """Nearest-free upsampling back to the full frame (bilinear by zoom), cropped / padded to shape."""
    if f == 1:
        return a
    z = ndi.zoom(a, f, order=1)
    out = np.empty(shape, np.float32)
    h, w = min(shape[0], z.shape[0]), min(shape[1], z.shape[1])
    out[:h, :w] = z[:h, :w]
    if h < shape[0]:
        out[h:] = out[h - 1:h]
    if w < shape[1]:
        out[:, w:] = out[:, w - 1:w]
    return out
