"""Score a solution on the SEM twin exactly as the organisers' evaluate.py does (GuardedSession, official score_s2),
but on a chosen twin port, one seed per call, result appended to a JSON-lines file.

    python eval_twin.py <solution.py> <task> <seed> <port> <label>
"""
import importlib.util, json, sys, time, traceback
from pathlib import Path
import numpy as np
sys.path.insert(0, "/home/tanacko/Documents/Doktorat/Hakaton/challenges")
sys.path.insert(0, "/home/tanacko/Documents/Doktorat/Hakaton/challenges/sem_3d_surface")
from evaluate import GuardedSession, load_solution
from mlm3.sem import open_session
from mlm3.sem import score as sc

sol, task, seed, port, label = sys.argv[1], sys.argv[2], int(sys.argv[3]), int(sys.argv[4]), sys.argv[5]
OUT = Path(__file__).resolve().parent / "eval"
res = dict(label=label, solution=sol, task=task, seed=seed, port=port, score=0.0)
try:
    mod = load_solution(sol)
    s = open_session(task, seed, port=port)
    res["backend"] = s.backend
    t0 = time.time()
    out = mod.solve_s2(GuardedSession(s))
    res["wall_s"] = time.time() - t0
    res["instrument_s"] = s.clock_s
    r = sc.score_s2(s, out["height_um"], out["focus_wd_mm"], task=task)
    res.update({k: (float(v) if isinstance(v, (np.floating, np.integer, float)) else v) for k, v in r.items()})
    np.savez_compressed(OUT / f"{label}_{task}_s{seed}.npz", **{k: np.asarray(v) for k, v in out.items() if v is not None})
except Exception as ex:
    res["error"] = "%s: %s" % (type(ex).__name__, ex); res["traceback"] = traceback.format_exc()
with open(OUT / "results.jsonl", "a") as f:
    f.write(json.dumps(res, default=str) + "\n")
print(json.dumps({k: v for k, v in res.items() if k != "traceback"}, default=str))
