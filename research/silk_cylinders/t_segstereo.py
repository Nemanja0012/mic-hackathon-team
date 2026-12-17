import numpy as np, cv2, json, math, time, sys
from scipy import ndimage as ndi
from stereo import stage_y_dir, rectify, unrectify, to8
from segment import rims, regions, robust_planes, eval_planes
task, seed, T = sys.argv[1], int(sys.argv[2]), int(sys.argv[3])
D = "/home/tanacko/Documents/Doktorat/Hakaton/data/tilt"
d = np.load(f"{D}/{task}_s{seed}.npz"); meta = json.load(open(f"{D}/{task}_s{seed}.json"))
pix = {"S2-c": 0.09799, "S2-d": 0.0245}[task]; e = stage_y_dir(meta["angle"])
ht = -d["t0_sr2_wd"].astype(np.float64) * 1e6
def rms(h):
    err = (h - ht); ok = np.isfinite(err); err = err[ok] - np.mean(err[ok]); return np.sqrt(np.mean(err**2)), ok.mean()
t0 = time.time()
R = d["t0_sr2"].astype(np.float32); V = d[f"t{T}_sr2"].astype(np.float32)
k = math.tan(math.radians(T)) / pix
Rr, _ = rectify(cv2.GaussianBlur(R, (0, 0), 1.0), e); Vr, _ = rectify(cv2.GaussianBlur(V, (0, 0), 1.0), e, 1 / math.cos(math.radians(T)))
nd = int(math.ceil(80 * k / 16)) * 16 + 16
sg = cv2.StereoSGBM_create(minDisparity=0, numDisparities=nd, blockSize=11, P1=8*121, P2=128*121, uniquenessRatio=0, disp12MaxDiff=-1, speckleWindowSize=0, mode=cv2.STEREO_SGBM_MODE_SGBM_3WAY)
disp = sg.compute(to8(Rr, 0, 255), to8(Vr, 0, 255)).astype(np.float32) / 16; disp[disp < 0.5] = np.nan
hpx = unrectify(disp / k, R.shape, e)
print("sgbm per pixel RMS", rms(hpx), f"{time.time()-t0:.1f}s")
rim, th = rims(R); lab, n = regions(rim)
coef, scale, cnt = robust_planes(lab, n, hpx)
hp = eval_planes(lab, coef); hp[lab == 0] = np.nan
print("regions", n, "core plane RMS", rms(hp), f"{time.time()-t0:.1f}s")
# fill rim pixels: (a) nearest region
_, (iy, ix) = ndi.distance_transform_edt(lab == 0, return_indices=True)
near = lab[iy, ix]
ha = eval_planes(near, coef); print("(a) nearest region:", rms(ha))
# (b/c) candidates: regions within r px; pick (b) highest, (c) closest to local median SGBM height
r = 7
cands = []
for dy in range(-r, r + 1, 2):
    for dx in range(-r, r + 1, 2):
        if dx * dx + dy * dy <= r * r:
            cands.append(np.roll(np.roll(lab, dy, 0), dx, 1))
C = np.array(cands); vals = np.stack([eval_planes(c, coef) for c in C]); vals[C == 0] = np.nan
loc = ndi.median_filter(np.nan_to_num(hpx, nan=np.nanmedian(hpx)), 5)
hb = np.where(lab > 0, hp, np.nanmax(vals, 0)); hb = np.where(np.isfinite(hb), hb, ha); print("(b) highest neighbour:", rms(hb))
dd = np.abs(vals - loc[None]); dd[~np.isfinite(dd)] = 1e9; pick = dd.argmin(0)
hc = np.take_along_axis(vals, pick[None], 0)[0]; hc = np.where(lab > 0, hp, hc); hc = np.where(np.isfinite(hc), hc, ha); print("(c) closest to local SGBM:", rms(hc))
np.save(f"/home/tanacko/Documents/Doktorat/Hakaton/data/hc_{task}_{seed}_{T}.npy", hc.astype(np.float32))
print(f"total {time.time()-t0:.1f}s")
