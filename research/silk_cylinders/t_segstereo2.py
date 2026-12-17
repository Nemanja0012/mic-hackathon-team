import numpy as np, cv2, json, math, time, sys
from scipy import ndimage as ndi
from stereo import stage_y_dir, rectify, unrectify, to8
from segment import rims, regions, robust_fit
task, seed, T = sys.argv[1], int(sys.argv[2]), int(sys.argv[3])
D = "/home/tanacko/Documents/Doktorat/Hakaton/data/tilt"
d = np.load(f"{D}/{task}_s{seed}.npz"); meta = json.load(open(f"{D}/{task}_s{seed}.json"))
pix = {"S2-c": 0.09799, "S2-d": 0.0245}[task]; e = stage_y_dir(meta["angle"])
ht = -d["t0_sr2_wd"].astype(np.float64) * 1e6
def rms(h, m=None):
    err = (h - ht); ok = np.isfinite(err) if m is None else np.isfinite(err) & m; err = err[ok] - np.mean(err[ok]); return round(float(np.sqrt(np.mean(err**2))), 2), round(float(ok.mean()), 3)
R = d["t0_sr2"].astype(np.float32); V = d[f"t{T}_sr2"].astype(np.float32)
k = math.tan(math.radians(T)) / pix
Rr, _ = rectify(cv2.GaussianBlur(R, (0, 0), 1.0), e); Vr, _ = rectify(cv2.GaussianBlur(V, (0, 0), 1.0), e, 1 / math.cos(math.radians(T)))
nd = min(int(math.ceil(80 * k / 16)) * 16 + 16, 512)
sg = cv2.StereoSGBM_create(minDisparity=0, numDisparities=nd, blockSize=11, P1=8*121, P2=128*121, uniquenessRatio=0, disp12MaxDiff=-1, speckleWindowSize=0, mode=cv2.STEREO_SGBM_MODE_SGBM_3WAY)
disp = sg.compute(to8(Rr, 0, 255), to8(Vr, 0, 255)).astype(np.float32) / 16; disp[disp < 0.5] = np.nan
hpx = unrectify(disp / k, R.shape, e)
rim, th = rims(R); lab, n = regions(rim)
for mv in (0.3, 0.6, 1.01):
    hp, frac = robust_fit(lab, n, hpx, min_valid=mv)
    _, (iy, ix) = ndi.distance_transform_edt(~np.isfinite(hp), return_indices=True)
    hf = hp[iy, ix]
    print(f"T {T} min_valid {mv}: core {rms(hp)}  all (nearest fill) {rms(hf)}")
import matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
hp, frac = robust_fit(lab, n, hpx, min_valid=0.6)
off = np.nanmedian(hp - ht)
fig, ax = plt.subplots(1, 3, figsize=(30, 8))
ax[0].imshow(R, cmap='gray'); ax[0].set_title('ref')
ax[1].imshow(np.clip(hpx - ht - off, -20, 20), cmap='bwr'); ax[1].set_title('per-pixel SGBM error (um, +-20)')
ax[2].imshow(np.clip(hp - ht - off, -20, 20), cmap='bwr'); ax[2].set_title('region fit error')
for a in ax: a.axis('off')
plt.tight_layout(); plt.savefig(f'/home/tanacko/Documents/Doktorat/Hakaton/data/segstereo_err_{T}.png', dpi=40)
