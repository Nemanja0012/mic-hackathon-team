import numpy as np, cv2, json, math, time, sys
from stereo import stage_y_dir, rectify, unrectify, to8
task, seed = sys.argv[1], int(sys.argv[2])
D = "/home/tanacko/Documents/Doktorat/Hakaton/data/tilt"
d = np.load(f"{D}/{task}_s{seed}.npz"); meta = json.load(open(f"{D}/{task}_s{seed}.json"))
pix = {"S2-c": 0.09799, "S2-d": 0.0245}[task]
e = stage_y_dir(meta["angle"]); print("e", e)
ht = -d["t0_sr2_wd"].astype(np.float64) * 1e6
def rms(h, m=None):
    err = (h - ht); ok = np.isfinite(err) if m is None else (np.isfinite(err) & m)
    err = err[ok] - np.median(err[ok]); return np.sqrt(np.mean(err**2)), ok.mean()
for T, sr in ((5, 2), (10, 2), (10, 0)):
    t0 = time.time()
    R = d[f"t0_sr{sr}"].astype(np.float32); V = d[f"t{T}_sr{sr}"].astype(np.float32)
    k = math.tan(math.radians(T)) / pix               # px per um
    Rr, _ = rectify(cv2.GaussianBlur(R, (0, 0), 1.0), e); Vr, _ = rectify(cv2.GaussianBlur(V, (0, 0), 1.0), e, 1 / math.cos(math.radians(T)))
    span = 90 * k; nd = int(math.ceil((span + 40) / 16)) * 16; mind = -int(20 * k) - 8
    for bs, p1, p2 in ((5, 8, 32), (7, 8, 64), (9, 8, 96), (11, 8, 128)):
        sg = cv2.StereoSGBM_create(minDisparity=mind, numDisparities=nd, blockSize=bs, P1=p1 * bs * bs, P2=p2 * bs * bs,
                                   uniquenessRatio=0, disp12MaxDiff=-1, speckleWindowSize=0, mode=cv2.STEREO_SGBM_MODE_SGBM_3WAY)
        disp = sg.compute(to8(Rr, 0, 255), to8(Vr, 0, 255)).astype(np.float32) / 16
        disp[disp < mind] = np.nan
        h = unrectify(disp / k, R.shape, e)
        r, cov = rms(h)
        hf = np.where(np.isfinite(h), h, np.nanmedian(h))
        r2, _ = rms(hf)
        print(f"T {T} sr {sr} bs {bs} P2 {p2}: RMS valid {r:.2f} um (cov {cov:.3f}), all {r2:.2f} um, {time.time()-t0:.1f}s")
