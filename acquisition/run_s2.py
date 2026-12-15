"""Scored S2 entry point: acquire a focus stack, reconstruct, return what score_s2 needs.

Usage (from the repo root):
    python -m acquisition.run_s2 S2-a 3 harness
"""
import sys
import time

import numpy as np

from acquisition import stacks


def _reconstruct(frames, meta):
    """Use reconstruction/s2.py when it exists. Otherwise a plain sharpest-frame fusion, only so this
    script can be tested end to end. Replace by the reconstruction owner's function as soon as it lands."""
    try:
        from reconstruction.s2 import reconstruct
        return reconstruct(frames, meta)
    except ImportError:
        from scipy.ndimage import laplace, median_filter, uniform_filter
        stack = np.array([f.astype(float) for f in frames])
        sharp = np.array([uniform_filter(laplace(uniform_filter(f, 2)) ** 2, 25) / (uniform_filter(f, 25) + 1)
                          for f in stack])
        k = median_filter(np.argmax(sharp, axis=0), 15)
        wds = np.array([e["wd_mm"] for e in meta["frames"]])
        wd_px = wds[k]
        return {"image": np.take_along_axis(stack, k[None], 0)[0].astype(np.uint8),
                "focus_wd_mm": wd_px.astype(np.float32),
                "height_um": ((np.median(wds) - wd_px) * 1e3).astype(np.float32)}


def run(s, step_factor=1.0, save_to=None):
    """Acquire, reconstruct, and leave the scored field as the last grabbed frame.

    Returns (result, meta). result has image, focus_wd_mm and height_um (see INTERFACES.md).
    Score it with: score_s2(s, result["height_um"], result["focus_wd_mm"])
    """
    sem, _ = stacks._mlm3()
    wd0 = stacks.setup_s2(s)
    wds = stacks.plan_wds_mm(s.task, wd0, step_factor)
    frames, meta = stacks.focus_stack(s, wds)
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
