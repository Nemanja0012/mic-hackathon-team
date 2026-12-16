"""Write small S2 frame sets (zips) for the browser tests: make_samples.py <out dir> <count>."""
import io
import json
import sys
import zipfile
from pathlib import Path

import numpy as np
from PIL import Image


def frame_set(i, n=3):
    wds = [5.0 + i * 0.01 + k * 0.002 for k in range(n)]
    meta = {"kind": "focus_stack", "task": "S2-a", "seed": 3, "image_size": [256, 192],
            "frames": [{"file": f"frames/{k:03d}.png", "wd_mm": w} for k, w in enumerate(wds)]}
    rng = np.random.default_rng(i)
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        zf.writestr("meta.json", json.dumps(meta))
        for k in range(n):
            img = (rng.random((192, 256)) * 60 + 80 + k * 10).astype(np.uint8)
            b = io.BytesIO()
            Image.fromarray(img).save(b, "PNG")
            zf.writestr(f"frames/{k:03d}.png", b.getvalue())
    return buf.getvalue()


if __name__ == "__main__":
    out, count = Path(sys.argv[1]), int(sys.argv[2])
    out.mkdir(parents=True, exist_ok=True)
    for i in range(1, count + 1):
        (out / f"sample{i:02d}.zip").write_bytes(frame_set(i))
