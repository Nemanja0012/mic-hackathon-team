"""For every sample: measure how well spheres explain the data (no truth) and, for development only, score each option."""
from common import *
import sys, json
import numpy as np
from fuse import fuse
from surface import surface, explained
from cloud_spheres import cloud_spheres
from image_spheres import image_spheres
from mlm3.sem.score import S3_TASKS
from scipy.spatial import cKDTree

(HERE.parent / "results").mkdir(exist_ok=True)
for t, data in DATA.items():
    tau, roi = S3_TASKS[t]["tau_nm"] * 1e-3, S3_TASKS[t]["roi_um"]
    P = fuse(data, tau)
    np.save(HERE.parent / "results" / (t + "_cloud.npy"), P)
    out = {"cloud": score(t, 3, P)["f_score"]}
    sc, zc = cloud_spheres(P, tau, roi)
    ec = explained(P, sc, zc, tau)
    if len(sc):
        S = surface(sc, zc, roi, tau, occluders=P)
        S = S[cKDTree(P).query(S, workers=-1)[0] > 1.25 * tau]
        out["fill"] = score(t, 3, np.concatenate([P, S]))["f_score"]
    si, zi, sup = image_spheres(data)
    ei = (0.0, 0.0)
    if si is not None:
        ei = explained(P, si, zi, tau)
        out["image"] = score(t, 3, surface(si, zi, roi, tau))["f_score"]
        np.save(HERE.parent / "results" / (t + "_image_spheres.npy"), si)
    np.save(HERE.parent / "results" / (t + "_cloud_spheres.npy"), sc)
    print("MEASURE %s | cloud spheres %d, explains %.2f/%.2f | image spheres %d, rim support %.2f, explains %.2f/%.2f | F %s"
          % (t, len(sc), *ec, 0 if si is None else len(si), sup, *ei, {k: round(v, 3) for k, v in out.items()}), flush=True)
