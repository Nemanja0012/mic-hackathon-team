"""Offline scoring of height maps against saved truth (train seeds of data/dense), with the official formula's
height term: 1 / (1 + RMS / 100 nm), RMS after removing the mean offset (score_s2)."""
import json
import glob
import numpy as np

D = "/home/tanacko/Documents/Doktorat/Hakaton/data/dense"


def load(task, seed):
    d = dict(np.load(f"{D}/{task}_s{seed}.npz"))
    d["meta"] = json.load(open(f"{D}/{task}_s{seed}.json"))
    d["h_true"] = -d["wd_true_m"].astype(np.float64) * 1e6     # um, up to an offset (score_s2)
    return d


def available(task):
    return sorted(int(f.split("_s")[-1][:-4]) for f in glob.glob(f"{D}/{task}_s*.npz"))


def rms_um(h, h_true, mask=None):
    e = (np.asarray(h, float) - h_true)
    if mask is not None:
        e = e[mask]
    e = e - e.mean()
    return float(np.sqrt(np.mean(e ** 2)))


def hfac(rms):
    return 1.0 / (1.0 + rms * 1e3 / 100.0)
