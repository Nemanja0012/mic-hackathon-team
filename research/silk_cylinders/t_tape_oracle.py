import numpy as np, sys
exec(open("t_segstereo2.py").read().split("for mv in")[0])
hp, frac = robust_fit(lab, n, hpx, min_valid=0.6)
_, (iy, ix) = ndi.distance_transform_edt(~np.isfinite(hp), return_indices=True); hf = hp[iy, ix]
tape = ht < ht.min() + 3
print("tape fraction", tape.mean())
h2 = hf.copy(); off = np.median((hf - ht)[~tape]); h2[tape] = ht[tape] + off
print("oracle tape, region-fit fibres:", rms(h2), " fibres only:", rms(hf, ~tape))
# dark-region detection without truth: region mean intensity
g = ndi.gaussian_filter(R, 3)
idx = np.arange(1, n + 1); mi = ndi.mean(g, lab, idx)
print("region mean intensity pct", np.percentile(mi, [5, 25, 50, 75, 95]).round(1))
tape_frac_r = ndi.mean(tape.astype(float), lab, idx)
for thr in (70, 80, 90, 100):
    pred = mi < thr
    print(f"thr {thr}: regions pred tape {pred.sum()}, true-tape regions {np.sum(tape_frac_r>0.5)}, agree {np.sum(pred==(tape_frac_r>0.5))}/{n}")
print("tape-region intensity", np.round(mi[tape_frac_r > 0.5], 0)); print("fibre-region intensity low end", np.sort(mi[tape_frac_r < 0.5])[:10].round(0))
