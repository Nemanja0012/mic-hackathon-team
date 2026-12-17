"""Region-aggregated depth from focus on the dense stacks (train seeds): regions from rims of a clean image (mean of
the 20 um stack), focus energy summed per region per frame, sub-frame peak; heights per region (flat), plus the
oracle (true median per region) for comparison."""
import numpy as np, sys, time
from scipy import ndimage as ndi
from offline import load, rms_um, hfac
from segment import rims, regions
task = sys.argv[1]; seeds = [int(s) for s in sys.argv[2].split(",")]
def fm(f, s1, s2):
    g = f.astype(np.float32)
    bp = ndi.gaussian_filter(g, s1) - ndi.gaussian_filter(g, s2)
    return bp * bp
for seed in seeds:
    d = load(task, seed); ht = d["h_true"]; w0 = d["meta"]["w0"] * 1e6
    t0 = time.time()
    clean = d["a20"].astype(np.float32).mean(0)
    rim, th = rims(clean); lab, n = regions(rim)
    idx = np.arange(1, n + 1)
    # oracle: true median per region, nearest fill
    med = ndi.median(ht, lab, idx)
    _, (iy, ix) = ndi.distance_transform_edt(lab == 0, return_indices=True); near = lab[iy, ix]
    ho = med[near - 1]
    print(f"seed {seed}: {n} regions, oracle flat-region RMS {rms_um(ho, ht):.2f} um  ({time.time()-t0:.1f}s)")
    for stack in ("a120", "a20"):
        hs = d[stack + "_h"]
        for s1, s2 in ((0.7, 1.5), (1.0, 2.5), (1.5, 4)):
            E = np.array([ndi.sum(fm(f, s1, s2), lab, idx) / ndi.sum(np.ones_like(ht), lab, idx) for f in d[stack]])  # [K, n]
            E = E / np.median(E, 0, keepdims=True)
            k = E.argmax(0); kc = np.clip(k, 1, len(hs) - 2)
            l = np.log(E + 1e-9); a, b, c = l[kc - 1, np.arange(n)], l[kc, np.arange(n)], l[kc + 1, np.arange(n)]
            den = a - 2 * b + c; off = np.where(den < 0, 0.5 * (a - c) / den, 0); off = np.clip(off, -1, 1)
            hr = np.interp(kc + off, np.arange(len(hs)), hs)       # height above w0 in frame units
            h = hr[near - 1]
            e = hr - (med + w0); e -= np.median(e)
            print(f"   {stack} s {s1},{s2}: RMS {rms_um(h, ht):.2f} um   region err MAD {np.median(np.abs(e)):.2f} p90 {np.percentile(np.abs(e),90):.2f}")
