"""Offline check of solvers/s2_bottom_up on the recorded practice stacks (up2/, with their reference heights).

Each recorded stack stands in for the microscope: the method asks for a grid point, gets that recorded frame and is
charged for it (instrument time of the stack x frames asked / frames recorded). The image moves sideways with focus
(about 0.3 px per um), and the recordings do not say at which focus their reference map was taken. So the harness,
not the method, tries every focus height of the recording for the reference and keeps the best fit: one unknown of
the recording, fitted per stack. A live run has no such unknown: the scorer uses the last frame grabbed. Score as mlm3.sem.score.score_s2,
with one stand-in: a pixel counts as in focus if the frame reported for it lies within half the depth of field
(info.json, dof_um) of the reference height. The method never sees the reference.

    python offline.py                 # all S2-a and S2-b stacks
    python offline.py S2-a_seed7 ...  # chosen stacks
Memory: frames are read from a memory map, a run holds at most about ten of them. One run at a time.
"""
import json
import sys
import time
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "solvers" / "s2_bottom_up")]
import core  # noqa: E402

UP2 = ROOT.parent / "up2"
CACHE = Path.home() / ".cache" / "s2stacks"


def load(label):
    d = UP2 / label
    info = json.loads((d / "info.json" if (d / "info.json").is_file() else d / "frames" / "meta.json").read_text())
    fr = sorted(info["frames"], key=lambda f: f["frame"])
    c = CACHE / (label + ".npy")
    if not c.is_file():
        from PIL import Image
        CACHE.mkdir(parents=True, exist_ok=True)
        np.save(c, np.stack([np.array(Image.open(p).convert("L")) for p in sorted((d / "frames").glob("*.png"))]))
    frames = np.load(c, mmap_mode="r")
    wd = np.array([f["wd_mm"] for f in fr])
    fh = np.array([f["height_um"] for f in fr])
    o = np.argsort(wd)
    ref = np.load(d / "truth_height_um.npz")["h"].astype(np.float64)
    return frames, o, wd[o], fh[o], info, ref


class Lazy:
    def __init__(self, frames, order):
        self.f, self.o, self.asked = frames, order, []

    def __getitem__(self, i):
        if int(i) not in self.asked:
            self.asked.append(int(i))
        return np.asarray(self.f[self.o[int(i)]])


def one(label, **kw):
    frames, o, wd, fh, info, ref = load(label)
    lazy = Lazy(frames, o)
    t0 = time.time()
    out = core.run(lazy, wd, info["pixel_nm"] * 1e-3, info["dof_um"], **kw)
    wall = time.time() - t0
    rate = np.array(out["shift_px_per_um"]) * 1e3                      # px per mm
    best = None
    for w in np.arange(wd.min(), wd.max() + 1e-9, 0.0005):             # the unknown focus of the reference map
        d = rate * (w - out["registered_to_wd_mm"])
        h = core._moved(out["height_um"], d[0], d[1]).astype(float)
        err = h - ref
        err -= err.mean()
        r = float(np.sqrt((err ** 2).mean()) * 1e3)
        if best is None or r < best[0]:
            best = (r, d)
    rms, d = best
    import cv2
    src = core._moved(out["src"].astype(np.float32), d[0], d[1], interp=cv2.INTER_NEAREST).astype(int)
    foc = float(np.mean(np.abs(fh[src] - ref) <= info["dof_um"] / 2))
    t = info["instrument_time_s"] * len(lazy.asked) / len(wd) + wall
    return dict(label=label, score=foc / (1 + rms / 100) / (1 + t / 600), in_focus=foc, rms_nm=rms, time_s=t,
                frames=len(lazy.asked), balls=out["n_balls"], extra=out["extra_frames"], wall_s=wall)


if __name__ == "__main__":
    kw = {a.split("=")[0]: float(a.split("=")[1]) for a in sys.argv[1:] if "=" in a}
    labels = [a for a in sys.argv[1:] if "=" not in a] or sorted(
        p.name for p in UP2.iterdir() if p.name.startswith(("S2-a", "S2-b")))
    rows = []
    for lab in labels:
        r = one(lab, **kw)
        rows.append(r)
        print("%-26s score %.3f  in focus %.3f  rms %5.0f nm  t %5.1f s  frames %2d (+%d)  balls %4d  wall %.1f s" % (
            lab, r["score"], r["in_focus"], r["rms_nm"], r["time_s"], r["frames"], r["extra"], r["balls"], r["wall_s"]), flush=True)
    for pre in ("S2-a", "S2-b"):
        g = [r for r in rows if r["label"].startswith(pre)]
        if g:
            print("%s MEAN (%d) score %.3f  min %.3f  rms %.0f nm  t %.1f s" % (pre, len(g), np.mean([r["score"] for r in g]),
                  min(r["score"] for r in g), np.mean([r["rms_nm"] for r in g]), np.mean([r["time_s"] for r in g])))
