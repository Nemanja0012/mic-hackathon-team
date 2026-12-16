"""usage: python score_ply.py model.ply [task] [seed]  (practice seed, harness truth)"""
import sys, os
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault("EDMORE", str(Path(__file__).resolve().parents[2] / "EDMORE"))
from mlm3.sem import open_session
from mlm3.sem.score import score_s3
task = sys.argv[2] if len(sys.argv) > 2 else "S3-a"
seed = int(sys.argv[3]) if len(sys.argv) > 3 else 3
s = open_session(task, seed, prefer="harness")
r = score_s3(s, sys.argv[1])
print({k: (round(v, 3) if isinstance(v, float) else v) for k, v in r.items() if k != "offset_um"}, "offset_um", [round(float(x), 3) for x in r["offset_um"]])
