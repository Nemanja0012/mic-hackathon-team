import os, sys, json
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE)); sys.path.insert(0, str(HERE.parent))
os.environ.setdefault("EDMORE", str(HERE.parents[1] / "EDMORE"))
ROOT = HERE.parents[1]
DATA = {"S3-a": ROOT / "S3-a_fused_roma_best/code/data/S3-a_seed3_fine", "S3-b": ROOT / "S3-b_fused_roma_best/code/data/S3-b_seed3_fine",
        "S3-c": ROOT / "S3-c_best/code/data/S3-c_seed3_fine", "S3-d": ROOT / "S3-d_best/code/data/S3-d_seed3_fine"}


def score(task, seed, P):
    """Practice-truth score of a point array (validation only)."""
    import tempfile
    from mlm3 import edmore; edmore.setup()
    from sem_twin import scene3d
    from mlm3.sem import open_session
    from mlm3.sem.score import score_s3
    f = str(Path(tempfile.mkdtemp()) / "m.ply")
    scene3d.save_ply(f, P)
    return score_s3(open_session(task, seed, prefer="harness"), f)
