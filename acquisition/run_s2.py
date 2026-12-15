"""Scored S2 entry point: acquire a focus stack, reconstruct, return what score_s2 needs.

Usage (from the repo root):
    python -m acquisition.run_s2 S2-a 3 harness
"""
import sys
import time

import numpy as np

from acquisition import stacks

# Fusion settings found on practice seed 3 (docs/EXPERIMENTS.md): (focus window px, median px, confidence smoothing).
# Tin balls (fine detail, small relief) like a small window and confidence-weighted smoothing. Silk paper (relief
# far above the depth of field) needs large windows: the focus signal is weak and noisy there.
FUSE = {"S2-a": (25, 15, (10, 3)), "S2-b": (25, 15, (10, 3)), "S2-c": (61, 61, None), "S2-d": (61, 61, None)}


def baseline_reconstruct(frames, meta, window=None, median=None, conf=None):
    """Sharpest frame per pixel, with a median filter on the frame index and optional confidence-weighted smoothing.
    Same contract as reconstruction/s2.py. Used until that module exists."""
    import cv2
    from scipy.ndimage import gaussian_filter
    w0, m0, c0 = FUSE.get(meta.get("task"), (25, 15, (10, 3)))
    window, median = window or w0, median or m0
    conf = c0 if conf is None else (conf or None)
    wds = np.array([e["wd_mm"] for e in meta["frames"]]) * 1e-3                    # m
    sh = np.array([stacks.sharpness(f, window) for f in frames], dtype=np.float32)
    k = np.argmax(sh, 0).astype(np.uint8)
    ratio = sh.max(0) / (np.median(sh, 0) + 1e-9)
    if median > 1:
        k = cv2.medianBlur(k, median)
    wd = wds[k].astype(np.float64)
    if conf:
        sigma, power = conf
        wg = np.clip(ratio - 1.0, 0, None) ** power
        wd = gaussian_filter(wd * wg, sigma) / (gaussian_filter(wg, sigma) + 1e-12)
    near = np.abs(wd[..., None] - wds).argmin(-1)                                  # the frame each pixel is taken from
    stack = np.array(frames)
    image = np.take_along_axis(stack, near[None], 0)[0]
    wd_ref = float(np.median(wds))
    return {"image": image.astype(np.uint8), "focus_wd_mm": (wds[near] * 1e3).astype(np.float32),
            "height_um": ((wd_ref - wd) * 1e6).astype(np.float32)}


def _reconstruct(frames, meta):
    try:
        from reconstruction.s2 import reconstruct
        return reconstruct(frames, meta)
    except ImportError:
        return baseline_reconstruct(frames, meta)


def run(s, step_factor=1.0, adaptive=True, save_to=None):
    """Acquire, reconstruct, and leave the scored field as the last grabbed frame.

    Returns (result, meta). result has image, focus_wd_mm and height_um (see INTERFACES.md).
    Score it with: score_s2(s, result["height_um"], result["focus_wd_mm"])
    """
    sem, _ = stacks._mlm3()
    wd0 = stacks.setup_s2(s)
    if adaptive:
        frames, meta = stacks.adaptive_focus_stack(s, step_factor=step_factor)
    else:
        frames, meta = stacks.focus_stack(s, stacks.plan_wds_mm(s.task, wd0, step_factor))
    if save_to:
        stacks.save_set(frames, meta, save_to)
    result = _reconstruct(frames, meta)
    # the scored frame is the last grabbed one: grab it at the task setting, at the median WD
    s.twin.Set("AP_WD", float(np.median(result["focus_wd_mm"])) * 1e-3)
    sem.grab(s.twin)
    meta["instrument_time_s"] = float(s.clock_s)
    return result, meta


if __name__ == "__main__":
    task = sys.argv[1] if len(sys.argv) > 1 else "S2-a"
    seed = int(sys.argv[2]) if len(sys.argv) > 2 else 3
    prefer = sys.argv[3] if len(sys.argv) > 3 else "harness"
    sem, _ = stacks._mlm3()
    from mlm3.sem.score import score_s2
    s = sem.open_session(task, seed, prefer=prefer)
    t0 = time.time()
    result, meta = run(s)
    print("%d frames, instrument time %.0f s, wall %.0f s" % (len(meta["frames"]), meta["instrument_time_s"],
                                                              time.time() - t0))
    print(score_s2(s, result["height_um"], result["focus_wd_mm"]))
