"""Rebuild the best S3-d model from the saved frames and RoMa matches, mesh it and score.
usage (from this folder):  ..\\venv\\Scripts\\python run_best.py"""
import os, subprocess, sys
from pathlib import Path
HERE = Path(__file__).resolve().parent
env = dict(os.environ, AVG="0", CELL="0.007", MINDT="0", MAXDT="10", NOINLENS="0", EXTRA="")
env.setdefault("EDMORE", str(HERE.parent / "EDMORE"))
R = HERE / "results"
def run(*a):
    subprocess.run([sys.executable, *map(str, a)], cwd=HERE / "code", env=env, check=True)
run("fuse_roma.py", "S3-d_seed3_fine", R / "roma_model.ply", "1.0", "0.1", "2", "0.015")
run("fill.py", R / "roma_model.npy", R / "filled_model.ply", "0.025")
run("mesh.py", R / "filled_model.npy", R / "filled_mesh.ply", "0.012")
for name in ("roma_model.ply", "filled_model.ply", "filled_mesh.ply"):
    run("score_ply.py", R / name)
