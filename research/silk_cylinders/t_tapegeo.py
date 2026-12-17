import numpy as np, sys
from offline import load, available, rms_um, hfac
from segment import rims, regions
import silk_regions as S
task = sys.argv[1]; kw = dict(s1=2, s2=5) if task == "S2-d" else dict(s1=1, s2=2.5)
rows = []
for seed in available(task):
    d = load(task, seed); ht = d["h_true"]; h20 = d["a20_h"]
    seg = (d["a20"][[np.argmin(abs(h20 - 15)), np.argmin(abs(h20 - 50))]] if task == "S2-c" else d["a20"][(h20 >= -10) & (h20 <= 70)]).astype(np.float32).mean(0)
    st, hs = list(d["a120"][::3]), d["a120_h"][::3]
    rim, _ = rims(seg); lab, n = regions(rim)
    E = S.region_energy(st, lab, n, **kw); level = S.peak_heights(E, hs)
    tp = S.tape_regions(seg, lab, n)
    cnt = np.bincount(lab.ravel(), minlength=n + 1)[1:]
    fib = ~tp & (cnt >= 2000)
    ref = {q: np.percentile(level[fib], q) for q in (5, 10, 20)}
    tm = tp[np.maximum(lab, 1) - 1] & (lab > 0)
    true_tape = np.median(ht[tm] + d["meta"]["w0"] * 1e6) if tm.any() else np.nan
    rows.append((seed, d, lab, n, level, tp, ref, true_tape))
    print(f"seed {seed}: tape regions {tp.sum()}, true tape {true_tape:.1f}, fibre p5/p10/p20 {ref[5]:.1f}/{ref[10]:.1f}/{ref[20]:.1f}", flush=True)
for q in (5, 10, 20):
    gaps = np.array([r[6][q] - r[7] for r in rows])
    res = []
    for i, (seed, d, lab, n, level, tp, ref, tt) in enumerate(rows):
        g = np.delete(gaps, i).mean()                    # leave this seed out
        lv0 = level.copy(); lv1 = level.copy(); lv1[tp] = ref[q] - g
        h0 = lv0[S.rim_to_upper(lab, lv0) - 1]; h1 = lv1[S.rim_to_upper(lab, lv1) - 1]
        res.append((rms_um(h0, d["h_true"]), rms_um(h1, d["h_true"])))
    res = np.array(res)
    print(f"fibre p{q}: gap {gaps.mean():.1f} +- {gaps.std():.1f} um; RMS {res[:,0].mean():.2f} -> {res[:,1].mean():.2f} um per seed {np.round(res[:,1],2)}", flush=True)
