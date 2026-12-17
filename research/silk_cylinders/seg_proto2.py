import numpy as np, time
from scipy import ndimage as ndi
d = np.load('/home/tanacko/Documents/Doktorat/Hakaton/data/S2-c_s5_first.npz')
im = d['img'].astype(np.float32); h = -d['wd_true_m'] * 1e6
X, Y = np.meshgrid(np.arange(im.shape[1], dtype=np.float32), np.arange(im.shape[0], dtype=np.float32))
def planefit(lab, h, n):
    # fast per-label plane least squares via sums
    idx = np.arange(1, n + 1); out = np.zeros_like(h)
    S = lambda a: ndi.sum(a, lab, idx)
    n0, sx, sy, sxx, syy, sxy = S(np.ones_like(X)), S(X), S(Y), S(X*X), S(Y*Y), S(X*Y)
    sh, shx, shy = S(h), S(h*X), S(h*Y)
    M = np.stack([np.stack([n0, sx, sy], -1), np.stack([sx, sxx, sxy], -1), np.stack([sy, sxy, syy], -1)], 1)
    b = np.stack([sh, shx, shy], -1)
    M += np.eye(3)[None] * 1e-3
    c = np.linalg.solve(M, b[..., None])[..., 0]
    m = lab > 0
    L = lab[m] - 1
    out[m] = c[L, 0] + c[L, 1] * X[m] + c[L, 2] * Y[m]
    return out
for sg, pct, sz in ((1.5, 85, 9), (2.0, 85, 9), (2.0, 80, 9), (2.0, 88, 9), (2.0, 85, 13), (3.0, 85, 13)):
    t0 = time.time()
    g = ndi.gaussian_filter(im, sg)
    th = g - ndi.grey_opening(g, size=(sz, sz))
    rim = th > np.percentile(th, pct)
    rim = ndi.binary_opening(rim, iterations=1)
    rim = ndi.binary_closing(rim, iterations=3) | rim
    lab, n = ndi.label(~rim)
    sizes = ndi.sum(np.ones_like(h), lab, np.arange(1, n + 1))
    small = np.where(sizes < 400)[0] + 1
    lab[np.isin(lab, small)] = 0
    # assign rim/small pixels to the nearest region
    _, (iy, ix) = ndi.distance_transform_edt(lab == 0, return_indices=True)
    full = lab[iy, ix]
    lab2, n2 = ndi.label(full > 0)  # dummy
    hp = planefit(full, h, n)
    e = hp - h; e -= e.mean()
    core = ~ndi.binary_dilation(lab == 0, iterations=2)
    ec = (hp - h)[core]; ec -= ec.mean()
    print(f"sg {sg} pct {pct} sz {sz}: regions {(sizes>=400).sum()}  oracle-plane RMS all {np.sqrt((e**2).mean()):.2f} um, core {np.sqrt((ec**2).mean()):.2f} um (core frac {core.mean():.2f})  {time.time()-t0:.1f}s")

print("--- rim pixels to the higher neighbour (oracle heights) ---")
g = ndi.gaussian_filter(im, 1.5); th = g - ndi.grey_opening(g, size=(9, 9))
rim = th > np.percentile(th, 85); rim = ndi.binary_opening(rim, iterations=1); rim = ndi.binary_closing(rim, iterations=3) | rim
lab, n = ndi.label(~rim)
sizes = ndi.sum(np.ones_like(h), lab, np.arange(1, n + 1)); lab[np.isin(lab, np.where(sizes < 400)[0] + 1)] = 0
hp = planefit(lab, h, n)            # oracle plane per region, extended below
# extend each region's plane over a band of 12 px: max over neighbouring regions' planes
idx = np.arange(1, n + 1)
best = np.where(lab > 0, hp, -1e9)
cur = lab.copy()
for it in range(12):
    grow = ndi.grey_dilation(np.where(cur > 0, best, -1e9), size=(3, 3))
    # which label: take label of max neighbour
    lab_d = ndi.maximum_filter(np.where(cur > 0, cur, 0), size=3)
    fill = (cur == 0) & (grow > -1e8)
    cur[fill] = lab_d[fill]; best[fill] = grow[fill]
hp2 = planefit(cur, h, n)
e = hp2 - h; e -= e.mean(); print("assign by growth then oracle plane:", np.sqrt((e ** 2).mean()))
