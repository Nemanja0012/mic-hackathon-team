"""Evaluation against the practice truth (never used by the reconstruction)."""
import sys, os
from pathlib import Path
import numpy as np
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
os.environ.setdefault("EDMORE", str(ROOT.parent / "EDMORE"))
from scipy.spatial import cKDTree
from mlm3.sem import open_session
from mlm3.sem.score import s3_truth, score_s3, S3_TASKS


def truth_for(task="S3-b", seed=3):
    s = open_session(task, seed, prefer="harness")
    gt, n = s3_truth(s, task)
    return s, gt


def stats(P, gt, tau_um):
    """Share of points within tau of the truth (precision-like) and share of truth within tau of the points."""
    d, _ = cKDTree(gt).query(P)
    d2, _ = cKDTree(P).query(gt)
    return dict(n=len(P), prec=float(np.mean(d < tau_um)), rec=float(np.mean(d2 < tau_um)), med_nm=float(np.median(d) * 1e3))
