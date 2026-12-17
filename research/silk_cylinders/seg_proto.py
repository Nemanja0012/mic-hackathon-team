import numpy as np, sys, time
from scipy import ndimage as ndi
from skimage.segmentation import watershed
from skimage.feature import peak_local_max
import matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
d = np.load('/home/tanacko/Documents/Doktorat/Hakaton/data/S2-c_s5_first.npz')
im = d['img'].astype(np.float32); h = -d['wd_true_m'] * 1e6
t0 = time.time()
g = ndi.gaussian_filter(im, 2.0)
# ridge strength: white top-hat at the scale of the rim band
th = g - ndi.grey_opening(g, size=(9, 9))
rim = th > np.percentile(th, 85)
rim = ndi.binary_opening(rim, iterations=1)
dist = ndi.distance_transform_edt(~rim)
pk = peak_local_max(dist, min_distance=15, threshold_abs=4, labels=None)
mk = np.zeros(im.shape, np.int32); mk[tuple(pk.T)] = np.arange(1, len(pk) + 1)
lab = watershed(th, mk)
print('regions', lab.max(), 'time', time.time() - t0)
# oracle: every region set to its true median height -> RMS (ceiling of piecewise-constant regions)
idx = np.arange(1, lab.max() + 1)
med = ndi.median(h, lab, idx); hc = med[lab - 1]
mean = ndi.mean(h, lab, idx); hm = mean[lab - 1]
e = hc - h; e -= e.mean(); print('oracle piecewise median RMS um', np.sqrt((e**2).mean()))
e = hm - h; e -= e.mean(); print('oracle piecewise mean RMS um', np.sqrt((e**2).mean()))
# oracle plane per region
X, Y = np.meshgrid(np.arange(im.shape[1]), np.arange(im.shape[0]))
hp = np.zeros_like(h)
for r in idx:
    m = lab == r
    A = np.c_[np.ones(m.sum()), X[m], Y[m]]
    c = np.linalg.lstsq(A, h[m], rcond=None)[0]; hp[m] = A @ c
e = hp - h; e -= e.mean(); print('oracle plane RMS um', np.sqrt((e**2).mean()))
fig, ax = plt.subplots(1, 2, figsize=(20, 7.5)); ax[0].imshow(rim, cmap='gray'); ax[1].imshow(lab % 20, cmap='tab20')
plt.savefig('/home/tanacko/Documents/Doktorat/Hakaton/data/seg_proto.png', dpi=60)
