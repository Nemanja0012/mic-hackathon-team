"""Rebuild the best S3-a model (sphere fit) from the saved InLens frames, mesh it and score both.
usage (from this folder):  ..\\venv\\Scripts\\python run_best.py"""
import os, subprocess, sys
from pathlib import Path
HERE = Path(__file__).resolve().parent
env = dict(os.environ)
env.setdefault("EDMORE", str(HERE.parent / "EDMORE"))
R = HERE / "results"
def run(*a):
    subprocess.run([sys.executable, *map(str, a)], cwd=HERE / "code", env=env, check=True)
run("spheres.py", "S3-a_seed3_fine", R / "spheres_model.ply")
run("mesh.py", "spheres", R / "spheres_xyzr.npy", R / "spheres_model.npy", R / "spheres_mesh.ply")
run("score_ply.py", R / "spheres_model.ply")
run("score_ply.py", R / "spheres_mesh.ply")
