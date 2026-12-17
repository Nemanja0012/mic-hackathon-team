import numpy as np, cv2, json, math
from stereo import stage_y_dir, rectify, unrectify
D = "/home/tanacko/Documents/Doktorat/Hakaton/data/tilt"
d = np.load(f"{D}/S2-c_s5.npz"); meta = json.load(open(f"{D}/S2-c_s5.json"))
pix = 0.09799; e = stage_y_dir(meta["angle"]); T = 10
R = d["t0_sr2"].astype(np.float32); V = d["t10_sr2"].astype(np.float32)
W0 = d["t0_sr2_world"].astype(np.float64); W1 = d["t10_sr2_world"].astype(np.float64)
c = W0.reshape(-1, 3).mean(0)
# true correspondence: fit pixel(world) affine on view 10 then apply to view-0 world points
H, Wd = R.shape; v, u = np.mgrid[0:H, 0:Wd]
A1 = np.c_[(W1 - c).reshape(-1, 3), np.ones(H * Wd)]
cu = np.linalg.lstsq(A1[::97], u.ravel()[::97], rcond=None)[0]; cv_ = np.linalg.lstsq(A1[::97], v.ravel()[::97], rcond=None)[0]
A0 = np.c_[(W0 - c).reshape(-1, 3), np.ones(H * Wd)]
mu = (A0 @ cu).reshape(H, Wd).astype(np.float32); mv = (A0 @ cv_).reshape(H, Wd).astype(np.float32)
Vw = cv2.remap(V, mu, mv, cv2.INTER_LINEAR)
ncc = lambda a, b: np.corrcoef(a[100:-100, 100:-100].ravel(), b[100:-100, 100:-100].ravel())[0, 1]
print("NCC ref vs tilted warped with TRUE correspondence:", ncc(R, Vw), " vs unwarped:", ncc(R, V))
print("ref vs ref_b (noise only):", ncc(R, d["t0_sr2_b"].astype(np.float32)))
# displacement in image and its component along e
du, dv = mu - u, mv - v
print("true displacement along e (px): pct", np.percentile(du * e[0] + dv * e[1], [1, 50, 99]), " perp:", np.percentile(du * (-e[1]) + dv * e[0], [1, 50, 99]))
z = (W0[..., 2] - W0[..., 2].mean()) / 1e3
k = math.tan(math.radians(T)) / pix
pred = -z * math.sin(math.radians(T)) / pix
along = du * e[0] + dv * e[1]
# remove foreshortening term: along includes (cosT-1)*s
s = (u - (Wd - 1) / 2) * e[0] + (v - (H - 1) / 2) * e[1]
print("along - (cosT-1)s vs -z sinT/pix: residual pct", np.percentile(along - (math.cos(math.radians(T)) - 1) * s - pred, [1, 50, 99]))
