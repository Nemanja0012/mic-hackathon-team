import numpy as np, cv2, json, math, time, sys
from stereo import stage_y_dir, rectify, unrectify, to8
task, seed = sys.argv[1], int(sys.argv[2])
D = "/home/tanacko/Documents/Doktorat/Hakaton/data/tilt"
d = np.load(f"{D}/{task}_s{seed}.npz"); meta = json.load(open(f"{D}/{task}_s{seed}.json"))
pix = {"S2-c": 0.09799, "S2-d": 0.0245}[task]; e = stage_y_dir(meta["angle"])
ht = -d["t0_sr2_wd"].astype(np.float64) * 1e6
def rms(h):
    err = (h - ht); ok = np.isfinite(err); err = err[ok] - np.mean(err[ok]); return np.sqrt(np.mean(err**2)), ok.mean()
for T in (5, 10):
    R = d["t0_sr2"].astype(np.float32); V = d[f"t{T}_sr2"].astype(np.float32)
    k = math.tan(math.radians(T)) / pix
    Rr, _ = rectify(cv2.GaussianBlur(R, (0, 0), 1.0), e); Vr, _ = rectify(cv2.GaussianBlur(V, (0, 0), 1.0), e, 1 / math.cos(math.radians(T)))
    # truth: rectified disparity of the reference pixels  (true height map rectified)
    hr, _ = rectify(ht - ht.mean(), e)
    for sign in (1, -1):
        for c in (-50, 50):
            span = 90 * k; nd = int(math.ceil(span / 16)) * 16; mind = int(c - nd / 2)
            sg = cv2.StereoSGBM_create(minDisparity=mind, numDisparities=nd, blockSize=11, P1=8 * 121, P2=128 * 121,
                                       uniquenessRatio=0, disp12MaxDiff=-1, speckleWindowSize=0, mode=cv2.STEREO_SGBM_MODE_SGBM_3WAY)
            disp = sg.compute(to8(Rr, 0, 255), to8(Vr, 0, 255)).astype(np.float32) / 16
            disp[disp < mind] = np.nan
            h = unrectify(sign * disp / k, R.shape, e)
            r, cov = rms(h)
            print(f"T {T} sign {sign} centre {c} [{mind},{mind+nd}]: RMS {r:.2f} um cov {cov:.2f}; disp pct {np.nanpercentile(disp,[5,50,95]).round(1)}")
