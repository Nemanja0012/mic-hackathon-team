"""Silk paper height map from fibre regions (classical, no learning).

1. Regions: the bright fibre rims (white top-hat ridges of a clean image) cut the field into patches; on silk paper
   every height jump of the surface lies on such a rim, so each patch is one piece of one fibre (or of the tape).
2. Height per region: depth from focus, with the focus energy (band-pass squared) summed over all the region's
   pixels for every frame of a large-aperture focus stack, and a sub-frame peak. Thousands of pixels vote, so the
   noise of single pixels (shot noise at fast scan) averages out.
3. Rim pixels go to the higher of the regions next to them (the bright band is the flank of the upper fibre).
"""
import cv2
import numpy as np
from scipy import ndimage as ndi

from segment import rims, regions, offsets


def region_energy(stack, lab, n, s1=1.0, s2=2.5):
    """[K, n] focus energy per frame and region, each region's curve divided by its median."""
    idx = np.arange(1, n + 1)
    cnt = np.maximum(np.bincount(lab.ravel(), minlength=n + 1)[1:], 1)
    E = np.empty((len(stack), n), np.float64)
    L = lab.ravel()
    for k, f in enumerate(stack):
        g = np.asarray(f, np.float32)
        bp = cv2.GaussianBlur(g, (0, 0), s1) - cv2.GaussianBlur(g, (0, 0), s2)
        E[k] = np.bincount(L, weights=(bp * bp).ravel(), minlength=n + 1)[1:] / cnt
    return E / np.median(E, 0, keepdims=True)


def peak_heights(E, hs):
    K, n = E.shape
    k = E.argmax(0); kc = np.clip(k, 1, K - 2); j = np.arange(n)
    l = np.log(E + 1e-12)
    a, b, c = l[kc - 1, j], l[kc, j], l[kc + 1, j]
    den = a - 2 * b + c
    off = np.clip(np.where(den < 0, 0.5 * (a - c) / np.where(den < 0, den, -1), 0), -1, 1)
    return np.interp(kc + off, np.arange(K), np.asarray(hs, float))


def rim_to_upper(lab, level, r=6):
    """Every rim pixel (label 0) to the highest region within r px (by level), by a grey dilation of the level map;
    pixels with none in reach to the nearest region."""
    order = np.argsort(level, kind="stable")                 # rank of each region's level: dilate ranks, not values
    rank = np.empty(len(level), np.float32); rank[order] = np.arange(len(level), dtype=np.float32)
    rk = np.r_[np.float32(-1), rank][lab].astype(np.float32)
    disk = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * r + 1, 2 * r + 1))
    top = cv2.dilate(rk, disk)
    who = np.where(top >= 0, order[np.clip(top, 0, None).astype(np.int64)] + 1, 0)
    out = np.where(lab == 0, who, lab)
    if (out == 0).any():
        _, (iy, ix) = ndi.distance_transform_edt(out == 0, return_indices=True)
        out = out[iy, ix]
    return out


def reconstruct(stack, hs, seg_img, pct=85.0, r=6, s1=1.0, s2=2.5, min_px=400):
    """Height map (same units as hs: height above the reference WD, um) of the field."""
    rim, _ = rims(seg_img, pct=pct)
    lab, n = regions(rim, min_px=min_px)
    E = region_energy(stack, lab, n, s1, s2)
    level = peak_heights(E, hs)
    ext = rim_to_upper(lab, level, r)
    return level[ext - 1].astype(np.float32), dict(n_regions=n, labels=ext)
