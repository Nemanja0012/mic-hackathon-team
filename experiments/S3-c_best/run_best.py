"""Rebuild the best S3-c model from the saved frames and RoMa matches, mesh it and score.
usage (from this folder):  ..\\venv\\Scripts\\python run_best.py"""
import os, subprocess, sys
from pathlib import Path
HERE = Path(__file__).resolve().parent
env = dict(os.environ, AVG="0", CELL="0.027", MINDT="0", MAXDT="10", NOINLENS="0", EXTRA="", ZMIN="-5", ZMAX="12")
env.setdefault("EDMORE", str(HERE.parent / "EDMORE"))
R = HERE / "results"
def run(*a):
    subprocess.run([sys.executable, *map(str, a)], cwd=HERE / "code", env=env, check=True)
run("fuse_roma.py", "S3-c_seed3_fine", R / "roma_model.ply", "1.0", "0.1", "2", "0.035")
run("mesh.py", R / "roma_model.npy", R / "mesh.ply", "0.05")
run("heightmesh.py", R / "roma_model.npy", R / "mesh_solid.ply", "0.04")
for name in ("roma_model.ply", "mesh.ply"):
    run("score_ply.py", R / name)
