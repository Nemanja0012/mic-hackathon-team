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


def tape_regions(seg, lab, n, min_px=2000, min_gap=8.0):
    """Regions of the mounting tape (the pores' floor): the dark cluster of region brightness, by a two-cluster split
    (Otsu, weighted by region size) over regions of at least min_px pixels. Returns a boolean per region, or all
    False when the two clusters are less than min_gap grey levels apart."""
    idx = np.arange(1, n + 1)
    cnt = np.bincount(lab.ravel(), minlength=n + 1)[1:].astype(float)
    m = ndi.mean(seg, lab, idx)
    big = cnt >= min_px
    if big.sum() < 4:
        return np.zeros(n, bool)
    v, w = m[big], cnt[big]
    best, thr = -1, None
    for t in np.unique(v)[:-1]:
        a, b = v <= t, v > t
        wa, wb = w[a].sum(), w[b].sum()
        if wa == 0 or wb == 0:
            continue
        ma, mb = (v[a] * w[a]).sum() / wa, (v[b] * w[b]).sum() / wb
        between = wa * wb * (ma - mb) ** 2
        if between > best:
            best, thr, gap = between, t, mb - ma
    if thr is None or gap < min_gap:
        return np.zeros(n, bool)
    return big & (m <= thr)


def split_tiles(lab, n, tile, min_px):
    """Cut every region by a square grid of side `tile` px, so that a region spanning several fibres gets several
    heights. Pieces under min_px join the largest piece of the same region (or keep the whole region if none is
    big enough). Returns new labels 1..m (0 stays 0)."""
    H, W = lab.shape
    ty = (np.arange(H) // tile)[:, None]; tx = (np.arange(W) // tile)[None, :]
    nt = (W + tile - 1) // tile
    key = np.where(lab > 0, lab.astype(np.int64) * 100000 + ty * nt + tx, 0)
    u, inv = np.unique(key.ravel(), return_inverse=True)
    cnt = np.bincount(inv)
    reg = u // 100000
    keep = (cnt >= min_px) & (u > 0)
    # per region: the biggest piece is the fallback for the small ones
    target = np.arange(len(u))
    for r in np.unique(reg[u > 0]):
        ids = np.where(reg == r)[0]
        big = ids[keep[ids]]
        dest = big[np.argmax(cnt[big])] if len(big) else ids[np.argmax(cnt[ids])]
        small = ids[~keep[ids]] if len(big) else ids
        target[small] = dest
    new_ids = np.zeros(len(u), np.int64)
    roots = np.unique(target[u > 0])
    new_ids[roots] = np.arange(1, len(roots) + 1)
    out = new_ids[target][inv].reshape(H, W)
    out[lab == 0] = 0
    return out.astype(np.int32), len(roots)


def reconstruct(stack, hs, seg, pct=85.0, r=6, s1=1.0, s2=2.5, min_px=400, tape=False, tile=0, min_tile_px=1500):
    """Height map (same units as hs: height above the reference WD, um) of the field."""
    rim, _ = rims(seg, pct=pct)
    lab, n = regions(rim, min_px=min_px)
    if tile:
        lab, n = split_tiles(lab, n, tile, min_tile_px)
    E = region_energy(stack, lab, n, s1, s2)
    level = peak_heights(E, hs)
    info = dict(n_regions=n)
    if tape:
        is_tape = tape_regions(seg, lab, n)
        if is_tape.any():
            cnt = np.bincount(lab.ravel(), minlength=n + 1)[1:].astype(float)
            # one floor: the focus curves of all tape regions, weighted by size, summed
            curve = (E[:, is_tape] * cnt[is_tape]).sum(1) / cnt[is_tape].sum()
            level[is_tape] = peak_heights(curve[:, None], hs)[0]
            info["tape_regions"] = int(is_tape.sum())
    ext = rim_to_upper(lab, level, r)
    info["labels"] = ext
    return level[ext - 1].astype(np.float32), info
