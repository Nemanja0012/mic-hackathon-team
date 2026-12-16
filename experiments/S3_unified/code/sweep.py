from common import *
import numpy as np
from fuse import fuse
from mlm3.sem.score import S3_TASKS
for k, mv in ((0.5, 2), (0.6, 2), (0.75, 2), (1.0, 2), (0.6, 3)):
    row = []
    for t, d in DATA.items():
        r = score(t, 3, fuse(d, S3_TASKS[t]["tau_nm"] * 1e-3, k, mv))
        row.append(r["f_score"])
    print("RESULT k_vote %.2f votes %d | " % (k, mv) + " ".join("%s %.3f" % (t, f) for t, f in zip(DATA, row)) + " | mean %.3f" % np.mean(row), flush=True)
