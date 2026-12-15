"""Acquisition helpers: focus stacks and tilt series, saved in the frame-set format of INTERFACES.md.

Needs MLM3_Challenges and EDMORE next to this repo (see CONTEXT.md). Set EDMORE if it is elsewhere.
"""
import json
import os
import sys
from pathlib import Path

import numpy as np

# S2 depth of field in um for the 20 um aperture (spec table). The aperture must stay at 20 um or larger.
DOF_UM = {"S2-a": 4.0, "S2-b": 2.0, "S2-c": 33.0, "S2-d": 7.0}
# Height range (um, relative to the stub surface at WD0) that a stack should cover, per specimen.
HEIGHTS_UM = {"tin_balls": (-2.0, 12.0), "paper": (-12.0, 72.0)}


def _mlm3():
    """Import mlm3.sem from the MLM3_Challenges folder next to this repo (or $MLM3)."""
    here = Path(__file__).resolve().parents[1]
    root = Path(os.environ.get("MLM3", here.parent / "MLM3_Challenges"))
    if str(root) not in sys.path:
        sys.path.insert(0, str(root))
    os.environ.setdefault("EDMORE", str(here.parent / "EDMORE"))
    import mlm3.sem as sem
    from mlm3.sem.score import S2_TASKS
    return sem, S2_TASKS


def plan_wds_mm(task, wd0_m, step_factor=1.0, heights_um=None):
    """WD list (mm), highest point first. One step is step_factor x the depth of field.

    step_factor 1.0 keeps every pixel within half a depth of field of some frame. Smaller is safer and slower.
    """
    sem, S2_TASKS = _mlm3()
    spec = S2_TASKS[task]["specimen"]
    low, high = heights_um or HEIGHTS_UM[spec]
    top, bottom = max(low, high), min(low, high)
    step = max(1.0, DOF_UM[task] * step_factor)
    n = int(np.ceil((top - bottom) / step)) + 1
    heights = top - step * np.arange(n)
    return [float((wd0_m - h * 1e-6) * 1e3) for h in heights]


def setup_s2(s):
    """Put the session at the task's imaging settings. Returns WD0 in m (near the stub surface)."""
    sem, S2_TASKS = _mlm3()
    T = S2_TASKS[s.task]
    store = ["1024 * 768", "512 * 384", "2048 * 1536"][T["store"]]
    s.twin.Set("DP_IMAGE_STORE", store)
    s.twin.Set("AP_MAG", T["mag"])
    s.twin.Execute("CMD_SCANRATE5")
    s.twin.Set("DP_DETECTOR_TYPE", "InLens")
    return float(s.twin.Get("AP_WD", 0)[1])


def focus_stack(s, wd_list_mm):
    """Grab one frame at each working distance. Returns (frames, meta) as in INTERFACES.md."""
    sem, S2_TASKS = _mlm3()
    T = S2_TASKS[s.task]
    t0 = s.clock_s
    frames, entries = [], []
    for i, wd_mm in enumerate(wd_list_mm):
        s.twin.Set("AP_WD", wd_mm * 1e-3)
        img = np.asarray(sem.grab(s.twin), dtype=np.uint8)
        frames.append(img)
        entries.append({"file": "frames/%03d.png" % i, "wd_mm": float(wd_mm), "tilt_deg": 0.0, "rot_deg": 0.0,
                        "stage_mm": [float(v) for v in _stage_mm(s)]})
    h, w = frames[0].shape
    meta = {
        "kind": "focus_stack", "task": s.task, "seed": int(s.seed), "kv": float(T["eht_kv"]),
        "mag": float(T["mag"]), "pixel_nm": 1003.4e6 / T["mag"] / w, "detector": "InLens",
        "aperture_um": 20, "image_size": [int(w), int(h)],
        "instrument_time_s": float(s.clock_s - t0), "frames": entries,
    }
    return frames, meta


def tilt_series(s, views):
    """Placeholder for S3. views = [(tilt_deg, rot_deg), ...]. Not built yet."""
    raise NotImplementedError("S3 acquisition comes after the S2 baseline is scored")


def _stage_mm(s):
    try:
        pos = s.twin.GetStagePosition()
        return [float(v) * (1e3 if abs(float(v)) < 1.0 else 1.0) for v in pos[:3]]
    except Exception:
        return [0.0, 0.0, 0.0]


def save_set(frames, meta, folder):
    from PIL import Image
    folder = Path(folder)
    (folder / "frames").mkdir(parents=True, exist_ok=True)
    for f, e in zip(frames, meta["frames"]):
        Image.fromarray(np.asarray(f, dtype=np.uint8)).save(folder / e["file"])
    (folder / "meta.json").write_text(json.dumps(meta, indent=2))


def load_set(folder):
    from PIL import Image
    folder = Path(folder)
    meta = json.loads((folder / "meta.json").read_text())
    frames = [np.array(Image.open(folder / e["file"])) for e in meta["frames"]]
    return frames, meta
