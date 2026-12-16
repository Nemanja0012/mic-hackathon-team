"""Hand-in entry point for challenge 3.23 (GeminiSEM 3-D surfaces). Classical image processing only: no learning,
no weights, no language model.

    from solution import solve_s2, solve_s3
    out = solve_s2(session)            # {"image", "focus_wd_mm", "height_um"}, arrays of the task frame
    solve_s3(session, "model.ply")     # writes the 3-D model

Both use only the session and its SmartSEM calls (session.twin Get / Set / Execute / Grab / stage moves).
S2: solvers/s2_bottom_up (tin balls: substrate search, astigmatism correction, plane plus spheres; silk paper: focus
stack with sub-frame peak fit). S3: acquisition/run_s3.py and reconstruction/s3.py.
"""
import importlib.util
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


class _Episode:
    """What a solver needs from the team's bench, without the bench: the session and a scratch folder."""

    def __init__(self, session):
        self.session = session
        self.task = session.task
        self.workdir = Path(tempfile.mkdtemp(prefix="mh3_"))

    def progress(self, *a, **k):
        pass

    def log(self, *a, **k):
        pass


def _solver(name):
    spec = importlib.util.spec_from_file_location("mh3_solver_" + name, ROOT / "solvers" / name / "solver.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod.SOLVER


def solve_s2(session) -> dict:
    solver = _solver("s2_bottom_up")
    out = solver.solve(_Episode(session), dict(solver.params))
    return {"image": out["image"], "focus_wd_mm": out["focus_wd_mm"], "height_um": out["height_um"]}


def solve_s3(session, out_path):
    from acquisition import run_s3
    run_s3.run(session, out_path)
    return out_path
