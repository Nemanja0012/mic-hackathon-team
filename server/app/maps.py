"""Per-pixel maps of a reconstruction: working-distance preview, colour ranges and single-pixel values.

A result folder holds height_um.npy and focus_wd_mm.npy (one value per pixel, see INTERFACES.md). This module
turns them into what the viewer shows. It only reads the two npy files, so it works for old runs and jobs too.
"""
from __future__ import annotations

import io
from functools import lru_cache
from pathlib import Path

import numpy as np

# "magma", 9 stops. The height map is viridis, so the two maps are never mistaken for each other.
MAGMA = ["#000004", "#180f3e", "#451077", "#721f81", "#b73779", "#f1605d", "#fd9567", "#fec98d", "#fcfdbf"]


def _rgb(h: str):
    return [int(h[i:i + 2], 16) for i in (1, 3, 5)]


_STOPS = np.array([_rgb(h) for h in MAGMA], dtype=np.float32)


def palette(n):
    """n colours that are easy to tell apart. Neighbouring levels jump by the golden angle in hue and alternate
    between lighter and darker, so two frames next to each other never look alike. Returns uint8 (n, 3)."""
    import colorsys
    out = []
    for i in range(n):
        hue = (i * 0.61803398875) % 1.0
        light = 0.50 if i % 2 == 0 else 0.68
        r, g, b = colorsys.hls_to_rgb(hue, light, 0.85)
        out.append([round(r * 255), round(g * 255), round(b * 255)])
    return np.array(out, dtype=np.uint8)


def hexes(rgb):
    return ["#%02x%02x%02x" % tuple(int(v) for v in c) for c in rgb]


MAX_LEVELS = 40


def wd_levels(path: Path, all_wds=None):
    """The working distances the legend lists, sorted ascending (short distance = high point).
    all_wds: the working distances of every frame that was recorded. With it the legend lists every frame, used or
    not. Without it, only the distinct values found in focus_wd_mm.npy. A map with more than 40 values is cut into
    40 equal steps."""
    if all_wds is not None and len(all_wds):
        u = np.unique(np.round(np.asarray(all_wds, np.float64), 5))
    else:
        a = np.asarray(load(path), np.float32)
        a = a[np.isfinite(a)]
        if a.size == 0:
            return []
        u = np.unique(a)
    if len(u) > MAX_LEVELS:
        u = np.linspace(float(u[0]), float(u[-1]), MAX_LEVELS)
    return [float(v) for v in u]


def _index_of(x, lv):
    """Index of the nearest level for every value of x (NaN goes to level 0, callers mask it)."""
    lv = np.asarray(lv, np.float64)
    xs = np.nan_to_num(np.asarray(x, np.float64), nan=lv[0])
    if len(lv) == 1:
        return np.zeros(xs.shape, dtype=int)
    i = np.searchsorted(lv, xs).clip(1, len(lv) - 1)
    return np.where(np.abs(xs - lv[i - 1]) <= np.abs(lv[i] - xs), i - 1, i)


def wd_legend(path: Path, all_wds=None):
    """One entry per level: its working distance (mm), colour and the share of pixels that have it (0 = unused)."""
    lv = wd_levels(path, all_wds)
    if not lv:
        return []
    a = np.asarray(load(path), np.float64)
    ok = np.isfinite(a)
    counts = np.bincount(_index_of(a[ok], lv), minlength=len(lv))
    share = counts / max(int(ok.sum()), 1)
    cols = hexes(palette(len(lv)))
    return [{"mm": round(v, 5), "color": c, "share": round(float(s), 4)} for v, c, s in zip(lv, cols, share)]


def colour_levels(x, levels):
    """RGB uint8 of x, each pixel taking the colour of its nearest level. NaN is black."""
    x = np.asarray(x, np.float64)
    rgb = palette(len(levels))[_index_of(x, levels)]
    rgb[~np.isfinite(x)] = 0
    return rgb


def colour(x, lo, hi):
    """RGB uint8 of x scaled to [lo, hi] on the magma stops. NaN is black."""
    x = np.asarray(x, np.float64)
    t = np.clip((x - lo) / max(hi - lo, 1e-12), 0, 1)
    pos = np.linspace(0, 1, len(_STOPS))
    rgb = np.stack([np.interp(t, pos, _STOPS[:, c]) for c in range(3)], axis=-1).astype(np.uint8)
    rgb[~np.isfinite(x)] = 0
    return rgb


@lru_cache(maxsize=32)
def _load(path: str, mtime: float):
    return np.load(path, mmap_mode="r")


def load(path: Path):
    return _load(str(path), path.stat().st_mtime)


def range_of(path: Path, digits: int):
    """1st and 99th percentile of an npy map, [lo, hi], the same range its preview is coloured with."""
    try:
        a = np.asarray(load(path), np.float64)
    except (OSError, ValueError):
        return None
    if not np.isfinite(a).any():
        return None
    lo, hi = np.nanpercentile(a, [1, 99])
    return [round(float(lo), digits), round(float(hi), digits)]


def wd_preview_png(folder: Path, all_wds=None, cache_name: str = "wd_frames.png") -> Path | None:
    """Discrete colour preview of focus_wd_mm.npy (one colour per working distance), written next to it on first
    use. None if there is no such map."""
    npy = folder / "focus_wd_mm.npy"
    if not npy.is_file():
        return None
    png = folder / cache_name
    if png.is_file() and png.stat().st_mtime >= npy.stat().st_mtime:
        return png
    from PIL import Image
    levels = wd_levels(npy, all_wds)
    if not levels:
        return None
    buf = io.BytesIO()
    Image.fromarray(colour_levels(np.asarray(load(npy), np.float64), levels)).save(buf, format="PNG", compress_level=1)
    tmp = png.with_suffix(".tmp")
    tmp.write_bytes(buf.getvalue())
    tmp.replace(png)
    return png


def pixel(folder: Path, x: int, y: int):
    """Values at column x, row y. None if the position is outside the maps."""
    h = load(folder / "height_um.npy")
    if not (0 <= y < h.shape[0] and 0 <= x < h.shape[1]):
        return None
    out = {"x": x, "y": y, "height_um": _num(h[y, x])}
    wd_path = folder / "focus_wd_mm.npy"
    if wd_path.is_file():
        out["focus_wd_mm"] = _num(load(wd_path)[y, x])
    return out


def _num(v):
    v = float(v)
    return round(v, 6) if np.isfinite(v) else None


def frame_wds_of_run(run_dir: Path):
    """Working distances (mm) of the focus stack of a bench run, from its meta.json. The last recorded frame is the
    scored grab at the median working distance, not part of the stack. None if the run has no meta.json."""
    import json
    try:
        frames = json.loads((run_dir / "meta.json").read_text())["frames"]
    except (OSError, ValueError, KeyError):
        return None
    wds = [f.get("wd_mm") for f in frames[:-1] if f.get("wd_mm") is not None]
    return wds or None


def frame_wds_of_job(out_dir: Path):
    import json
    try:
        return json.loads((out_dir / "frame_wds.json").read_text()) or None
    except (OSError, ValueError):
        return None
