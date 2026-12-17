import numpy as np, cv2, json, math
import matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
from stereo import stage_y_dir, rectify, unrectify, to8
D = "/home/tanacko/Documents/Doktorat/Hakaton/data/tilt"
d = np.load(f"{D}/S2-c_s5.npz"); meta = json.load(open(f"{D}/S2-c_s5.json"))
pix = 0.09799; e = stage_y_dir(meta["angle"]); T = 5
R = d["t0_sr2"].astype(np.float32); V = d[f"t{T}_sr2"].astype(np.float32)
k = math.tan(math.radians(T)) / pix
Rr, _ = rectify(cv2.GaussianBlur(R, (0, 0), 1.0), e); Vr, _ = rectify(cv2.GaussianBlur(V, (0, 0), 1.0), e, 1 / math.cos(math.radians(T)))
ht = -d["t0_sr2_wd"].astype(np.float64) * 1e6
hr, _ = rectify(ht.astype(np.float32), e); dtrue = (hr - np.median(hr)) * k
sg = cv2.StereoSGBM_create(minDisparity=2, numDisparities=96, blockSize=11, P1=8*121, P2=128*121, uniquenessRatio=0, disp12MaxDiff=-1, speckleWindowSize=0, mode=cv2.STEREO_SGBM_MODE_SGBM_3WAY)
disp = sg.compute(to8(Rr, 0, 255), to8(Vr, 0, 255)).astype(np.float32) / 16; disp[disp < 2] = np.nan
off = np.nanmedian(disp - dtrue)
fig, ax = plt.subplots(2, 2, figsize=(20, 15))
ax[0, 0].imshow(Rr[300:900, 600:1400], cmap='gray'); ax[0, 0].set_title('ref rectified (disparity along x)')
ax[0, 1].imshow(Vr[300:900, 600:1400], cmap='gray'); ax[0, 1].set_title('tilted 5 deg rectified')
ax[1, 0].imshow(dtrue + off, cmap='turbo', vmin=0, vmax=80); ax[1, 0].set_title('true disparity')
ax[1, 1].imshow(disp, cmap='turbo', vmin=0, vmax=80); ax[1, 1].set_title('SGBM')
plt.tight_layout(); plt.savefig('/home/tanacko/Documents/Doktorat/Hakaton/data/stereo_look.png', dpi=45)
print("offset", off)
