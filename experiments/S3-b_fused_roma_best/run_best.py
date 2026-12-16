"""Rebuild the best S3-b model from the saved InLens frames and RoMa matches, then score it.
usage (from this folder):  ..\\venv\\Scripts\\python run_best.py"""
import os, subprocess, sys
from pathlib import Path
HERE = Path(__file__).resolve().parent
env = dict(os.environ, AVG="0", CELL="0.05", MINDT="0", MAXDT="10", NOINLENS="0", EXTRA="")
env.setdefault("EDMORE", str(HERE.parent / "EDMORE"))
out = str(HERE / "results" / "rebuilt.ply")
def run(*a):
    subprocess.run([sys.executable, *a], cwd=HERE / "code", env=env, check=True)
run("fuse_roma.py", "S3-b_seed3_fine", out, "1.0", "0.1", "2", "0.15")
run("score_ply.py", out)
