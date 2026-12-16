"""Practice runs. Example: python silk_bench.py d,3,11,121,8 c,3,7,61,0
Fields: task suffix, seed, frame count (0 for Petar), focus window in pixels,
shift toward larger WD in micrometres. Launches a private local twin on 8463.
"""
import json
import sys
import os
from pathlib import Path
from PIL import Image
import numpy as np

from acquisition import silk, stacks

sem, tasks = stacks._mlm3()
from mlm3 import edmore
from mlm3.sem.api import Session
from mlm3.sem.score import score_s2


def bench(arg):
    suffix, *values = arg.split(",")
    seed, count, window, shift = map(int, values)
    if suffix not in ("c","d") or not 0 <= seed < 1000:
        raise ValueError("Use a silk-paper task and practice seed")
    task = "S2-" + suffix
    root = Path(__file__).resolve().parent.parent / "silk-results"
    detector = os.getenv("SILK_DETECTOR", "InLens")
    if detector == "SE2":
        root = root.parent / "silk-SE2"
    elif detector != "InLens":
        raise ValueError(detector)
    d = root / f"{task}_{seed}_edmore_{count}_w{window}_s{shift}"
    d.mkdir(exist_ok=True, parents=True)
    s = Session(task, seed, backend="edmore", port=8463)
    r, meta, frames, report = silk.run(s, count, {"window_px": window}, shift, detector)
    score = score_s2(s, r["height_um"], r["focus_wd_mm"])
    print(d.name, score, flush=True)
    report.update(detector=detector, score=score, window_px=window, shift_um=shift, cached=os.getenv("SILK_CACHE")=="1")
    stacks.save_set(frames, meta, d)
    Image.fromarray(r["image"]).save(d / "all_in_focus.png")
    for k in ("height_um", "focus_wd_mm"):
        np.save(d / k, r[k])
    truth = s.last_truth(["wd_true_m"])
    np.save(d / "truth_wd_m.npy", truth["wd_true_m"])
    report["true_pixel_nm"] = truth["pixel_size_m"] * 1e9
    (d / "score.json").write_text(json.dumps(report, indent=2))
    s.twin.ClosingControl()


if __name__ == "__main__":
    edmore.setup()
    from sem_twin.instrument import GeminiSemTwin
    from sem_twin.server import ApiServer
    from sem_twin.__main__ import load_settings
    cfg = load_settings()
    twin = GeminiSemTwin("geminisem_500", seed=20261117, start_beam_on=True,
                         column_model=cfg["column_model"], time_scale=cfg["startup"]["time_scale"])
    if os.getenv("SILK_CACHE") == "1":
        from practice_cache import enable
        enable()
    server = ApiServer(twin, "127.0.0.1", 8463)
    server.start()
    try:
        for arg in sys.argv[1:]:
            bench(arg)
    finally:
        server.stop()
