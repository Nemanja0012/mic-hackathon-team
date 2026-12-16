"""What a worker process runs for one job. Uses the real reconstruction code when it exists, else the mock."""
from __future__ import annotations

import importlib
import json
import shutil
import sys
import time
import zipfile
from pathlib import Path

import numpy as np

from . import config, jobs, maps, mock
from .ply import decimate_to, read_ply, write_ply

EXAMPLES = {
    "tin_balls_s2": {"kind": "s2", "seed": 3},
    "spheres_s3": {"kind": "s3", "seed": 3},
}


def find_meta(names):
    """Name of meta.json in a zip: at the root or inside one folder. None if absent."""
    cands = [n for n in names if n.endswith("meta.json") and n.count("/") <= 1 and not n.startswith("__MACOSX")]
    return min(cands, key=len) if cands else None


_TASK_KIND = {"s2": "focus_stack", "s3": "tilt_series"}


def normalize_meta(meta: dict, names, prefix: str = "") -> dict:
    """Accept the challenge export too (the up2 sample sets): no kind, no frames[].file, image_px.
    kind comes from task (S2 -> focus_stack, S3 -> tilt_series). A frame without a file is matched by its
    index to an image named "<index>_..." next to meta.json or in frames/. Returns a new dict; meta in the
    INTERFACES.md format comes back unchanged."""
    if not isinstance(meta, dict):
        return meta
    m = dict(meta)
    task = str(m.get("task") or "").lower()[:2]
    if "kind" not in m and task in _TASK_KIND:
        m["kind"] = _TASK_KIND[task]
    if "image_size" not in m and isinstance(m.get("image_px"), list):
        m["image_size"] = m["image_px"]
    frames = m.get("frames")
    if isinstance(frames, list) and any(isinstance(f, dict) and "file" not in f for f in frames):
        by_index, seen = {}, set()
        for n in names:
            rel = n[len(prefix):] if n.startswith(prefix) else None
            if rel is None or not rel.lower().endswith((".png", ".jpg", ".jpeg")):
                continue
            folder, _, base = rel.rpartition("/")
            head = base.split("_", 1)[0]
            if folder not in ("", "frames") or "_" not in base or not head.isdigit():
                continue
            k = int(head)
            if k in seen:
                by_index.pop(k, None)   # two images claim one index: ambiguous, leave the frame without a file
            else:
                seen.add(k)
                by_index[k] = rel
        out = []
        for i, f in enumerate(frames):
            if isinstance(f, dict) and "file" not in f:
                idx = f.get("frame", i)
                if isinstance(idx, int) and idx in by_index:
                    f = {**f, "file": by_index[idx]}
            out.append(f)
        m["frames"] = out
    return m


def safe_extract(zip_path: Path, dest: Path) -> Path:
    """Extract a frame set. Refuses paths that would leave dest. Returns the folder that holds meta.json."""
    dest = dest.resolve()
    with zipfile.ZipFile(zip_path) as zf:
        for n in zf.namelist():
            if not (dest / n).resolve().is_relative_to(dest):
                raise ValueError("the zip contains an unsafe path")
        zf.extractall(dest)
        names = zf.namelist()
        meta_name = find_meta(names)
    if meta_name is None:
        raise ValueError("meta.json not found in the zip")
    meta_path = dest / meta_name
    try:
        meta = json.loads(meta_path.read_text())
        fixed = normalize_meta(meta, names, meta_name[:-len("meta.json")])
        if fixed != meta:   # the loaders read meta.json from disk, so write the filled-in version back
            meta_path.write_text(json.dumps(fixed, indent=1))
    except (OSError, ValueError):
        pass   # left for the solver to report
    return meta_path.parent


def _import_reconstruction(name: str):
    """Import reconstruction.s2 or .s3 from the repo root. None if it does not exist yet."""
    root = str(config.REPO_ROOT)
    if root not in sys.path:
        sys.path.insert(0, root)
    try:
        return importlib.import_module(f"reconstruction.{name}")
    except ModuleNotFoundError as e:
        if e.name and e.name.split(".")[0] == "reconstruction" and e.name.endswith(("reconstruction", name)):
            return None
        raise


def _load_frames(root: Path, meta: dict):
    from PIL import Image
    return [np.array(Image.open(root / f["file"]).convert("L")) for f in meta["frames"]]


def _example_input(state) -> Path | None:
    """The frame folder of a real example (EXAMPLE_S2_DIR), or None: the example is then a mock."""
    if state["kind"] != "s2" or not config.EXAMPLE_S2_DIR:
        return None
    d = Path(config.EXAMPLE_S2_DIR)
    return d if (d / "meta.json").is_file() else None


def _run_s2(state, out: Path, input_root: Path | None, timings: dict) -> tuple[bool, list]:
    from PIL import Image
    seed = EXAMPLES.get(state["source"].get("name"), {}).get("seed", 3)
    mod = _import_reconstruction("s2") if input_root else None
    if mod is None:
        size = (2048, 1536)
        if input_root:
            size = tuple(json.loads((input_root / "meta.json").read_text()).get("image_size", size))
        t = time.perf_counter()
        files = mock.write_s2(out, size=size, seed=seed)
        timings["reconstruct_s"] = round(time.perf_counter() - t, 3)
        return True, files
    meta = json.loads((input_root / "meta.json").read_text())
    t = time.perf_counter()
    frames = _load_frames(input_root, meta)
    timings["load_s"] = round(time.perf_counter() - t, 3)
    t = time.perf_counter()
    res = mod.reconstruct(frames, meta, state.get("params"))   # the names are those of reconstruction.s2.PARAMS
    timings["reconstruct_s"] = round(time.perf_counter() - t, 3)
    Image.fromarray(res["image"]).save(out / "all_in_focus.png", compress_level=1)
    Image.fromarray(maps.height_rgb(res["height_um"])).save(out / "height_preview.png", compress_level=1)
    np.save(out / "height_um.npy", res["height_um"])
    np.save(out / "focus_wd_mm.npy", res["focus_wd_mm"])
    (out / "frame_wds.json").write_text(json.dumps([f["wd_mm"] for f in meta["frames"]]))   # for the legend
    return False, ["all_in_focus.png", "height_preview.png", "height_um.npy", "focus_wd_mm.npy"]


def _run_s3(state, out: Path, input_root: Path | None, timings: dict) -> tuple[bool, list]:
    seed = EXAMPLES.get(state["source"].get("name"), {}).get("seed", 3)
    lod = state["params"]["lod_faces"]
    mod = _import_reconstruction("s3") if input_root else None
    if mod is None:
        t = time.perf_counter()
        files = mock.write_s3(out, seed=seed, lod_faces=lod)
        timings["reconstruct_s"] = round(time.perf_counter() - t, 3)
        return True, files
    meta = json.loads((input_root / "meta.json").read_text())
    t = time.perf_counter()
    frames = _load_frames(input_root, meta)
    timings["load_s"] = round(time.perf_counter() - t, 3)
    t = time.perf_counter()
    mod.reconstruct(frames, meta, str(out / "model.ply"))
    timings["reconstruct_s"] = round(time.perf_counter() - t, 3)
    files = ["model.ply"]
    t = time.perf_counter()
    try:
        V, F = read_ply(out / "model.ply")
        V2, F2 = decimate_to(V, F, lod)
        write_ply(out / "model_lod.ply", V2, F2)
        files.append("model_lod.ply")
    except ValueError:
        pass  # a PLY we cannot read: the viewer falls back to model.ply
    timings["lod_s"] = round(time.perf_counter() - t, 3)
    return False, files


def run_job(job_id: str) -> None:
    """Entry point for the worker pool. Never raises: a failure is written into job.json."""
    state = jobs.read(job_id)
    if state is None:
        return
    timings = state.get("timings", {})
    try:
        state.update(status="running", started=jobs.now_iso())
        jobs.write(job_id, state)
        d = jobs.job_dir(job_id)
        out = d / "out"
        out.mkdir(exist_ok=True)
        input_root = None
        if state["source"]["type"] == "upload":
            t = time.perf_counter()
            input_root = safe_extract(d / "input.zip", d / "input")
            timings["extract_s"] = round(time.perf_counter() - t, 3)
        elif state["source"]["type"] == "example":
            input_root = _example_input(state)
        run = _run_s2 if state["kind"] == "s2" else _run_s3
        t0 = time.perf_counter()
        is_mock, files = run(state, out, input_root, timings)
        timings["total_s"] = round(time.perf_counter() - t0, 3)
        state.update(status="done", mock=is_mock, files=files, timings=timings, finished=jobs.now_iso())
        if state["source"]["type"] == "upload":
            shutil.rmtree(d / "input", ignore_errors=True)  # keep disk use down: the zip stays, frames go
    except Exception as e:  # noqa: BLE001 - the user gets the message, the log gets the rest
        import traceback
        traceback.print_exc()
        state.update(status="failed", error=f"{type(e).__name__}: {e}", timings=timings)
    jobs.write(job_id, state)
