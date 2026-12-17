import numpy as np, cv2, json, math, time, sys
from stereo import stage_y_dir, rectify, unrectify, to8, coarse_offset
task, seed = sys.argv[1], int(sys.argv[2])
D = "/home/tanacko/Documents/Doktorat/Hakaton/data/tilt"
d = np.load(f"{D}/{task}_s{seed}.npz"); meta = json.load(open(f"{D}/{task}_s{seed}.json"))
pix = {"S2-c": 0.09799, "S2-d": 0.0245}[task]
e = stage_y_dir(meta["angle"])
ht = -d["t0_sr2_wd"].astype(np.float64) * 1e6
def rms(h):
    err = (h - ht); ok = np.isfinite(err); err = err[ok] - np.mean(err[ok]); return np.sqrt(np.mean(err**2)), ok.mean()
for T, sr in ((5, 2), (10, 2)):
    t0 = time.time()
    R = d[f"t0_sr{sr}"].astype(np.float32); V = d[f"t{T}_sr{sr}"].astype(np.float32)
    k = math.tan(math.radians(T)) / pix
    Rr, _ = rectify(cv2.GaussianBlur(R, (0, 0), 1.0), e); Vr, _ = rectify(cv2.GaussianBlur(V, (0, 0), 1.0), e, 1 / math.cos(math.radians(T)))
    sc, sh = coarse_offset(Rr, Vr, k)
    # the disparity d satisfies Vr(X - d) = Rr(X): find the centre of the plausible disparities from the score curve
    # (here: shift with the max score; scores are of a(x+s) * b(x), so d = -s)
    c = -sh[np.argmax(sc)]
    span = 80 * k; nd = int(math.ceil(span / 16)) * 16; mind = int(c - nd / 2)
    for bs, p2 in ((7, 64), (11, 128), (15, 160)):
        sg = cv2.StereoSGBM_create(minDisparity=mind, numDisparities=nd, blockSize=bs, P1=8 * bs * bs, P2=p2 * bs * bs,
                                   uniquenessRatio=0, disp12MaxDiff=-1, speckleWindowSize=0, mode=cv2.STEREO_SGBM_MODE_SGBM_3WAY)
        disp = sg.compute(to8(Rr, 0, 255), to8(Vr, 0, 255)).astype(np.float32) / 16
        disp[disp < mind] = np.nan
        h = unrectify(disp / k, R.shape, e)
        r, cov = rms(h)
        hf = np.where(np.isfinite(h), h, np.nanmedian(h)); r2, _ = rms(hf)
        print(f"T {T} sr {sr} centre {c:.0f} range [{mind},{mind+nd}] bs {bs}: RMS valid {r:.2f} um (cov {cov:.3f}), all {r2:.2f} um, {time.time()-t0:.1f}s")
