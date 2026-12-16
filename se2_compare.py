"""Paired comparison on the practice fields. Run after silk_bench.py."""
import csv
import json
from pathlib import Path
from zipfile import ZipFile
import numpy as np
from PIL import Image
from scipy.ndimage import gaussian_filter
from reconstruction import s2_depth_from_focus as petar

base = Path(__file__).resolve().parents[1]
root = base / 'silk-SE2'
original = base / 'silk-results'


def load(d, name):
    return json.loads((d / name).read_text())


def get_pair(d):
    dirs = [original / d.name, d]
    a, b = [load(x, 'meta.json') for x in dirs]
    assert (a['detector'], b['detector']) == ('InLens', 'SE2')
    for k in ('task', 'kv', 'mag', 'pixel_nm', 'aperture_um', 'image_size', 'seed', 'frames'):
        assert a[k] == b[k], (d.name, k)
    logs = [load(x, 'score.json') for x in dirs]
    assert logs[0]['window_px'] == logs[1]['window_px']
    for log in logs:
        for item in log['stack'] + [log['final']]:
            assert item['mag'] == a['mag'] and abs(item['pixel_nm']-a['pixel_nm']) < .01
    t, t2 = [np.load(x/'truth_wd_m.npy') for x in dirs]
    assert np.array_equal(t, t2), "Different fields"
    heights = (float(t.max()) - t.astype(float))*1e6
    return dirs, a, logs, heights


def pore_detection(f, low, threshold):
    # One frame at the largest WD, 2 px Gaussian. Fit only on seed 3.
    g = np.rint(gaussian_filter(f.astype(np.float32), 2)).astype(np.uint8)
    if threshold is None:
        hits = np.cumsum(np.bincount(g[low], minlength=256))
        total = np.cumsum(np.bincount(g.ravel(), minlength=256))
        threshold = int(np.argmax(2*hits/(total+low.sum())))
    mask = g <= threshold
    dice = 2*(low & mask).sum() / (mask.sum()+low.sum())
    return threshold, mask, dice


def dual(frames, wds, window):
    # Equal weights after dividing by mean energy. No access to reference heights.
    energies = None
    for stack in frames:
        energy = petar.focus_energy(stack, 1., window)
        energy /= energy.mean()+1e-9
        if energies is None:
            energies = energy
        else:
            energies += energy
    h, k = petar.peak_gauss(energies, (wds.max()-wds)*1000)
    conf = energies.max(0)/(np.percentile(energies,10,axis=0)+1e-6)
    guide = gaussian_filter(np.take_along_axis(frames[0],k[None],0)[0].astype(np.float32),1.5)
    return petar.smooth_edge(h,conf,guide,lam=30.)


def evaluate(d, thresholds):
    dirs, meta, logs, truth = get_pair(d)
    low = truth < 3
    entries = meta['frames']
    wds = np.array([e['wd_mm'] for e in entries])
    frames = []
    rows = []
    masks = []
    for det, folder, log in zip(('InLens','SE2'),dirs,logs):
        stack = np.stack([np.asarray(Image.open(folder/e['file'])) for e in entries])
        assert stack.shape == (len(wds),1536,2048)
        frames.append(stack)
        wd = np.load(folder/'focus_wd_mm.npy')
        img = np.asarray(Image.open(folder/'all_in_focus.png'))
        ok = np.zeros(wd.shape, bool)
        for z, f in zip(wds,stack):
            ok |= (wd == np.float32(z)) & (f == img)
        assert ok.all()
        key = meta['task'],det
        if meta['seed'] != 3 and key not in thresholds:
            raise ValueError('Fit threshold on seed 3 first')
        th, mask, dice = pore_detection(stack[-1],low,thresholds.get(key))
        thresholds[key] = th
        masks.append(mask)
        h = np.load(folder/'height_um.npy')
        if det == 'InLens':
            primary = h
        err = h-truth
        err -= err.mean()
        score = log['score']
        assert abs(score['height_rms_nm']/1000-err.std()) < .001
        row = dict(task=meta['task'],seed=meta['seed'],detector=det,n=len(wds),window=log['window_px'],
                   focus_pct=100*score['in_focus_fraction'],rms_um=err.std(),score=score['score'],
                   time_s=score['time_s'],clip_pct=100*((stack==0)|(stack==255)).mean(),
                   low_pct=low.mean()*100,dark_threshold=th,dice=dice,
                   rms_low_um=np.sqrt(np.mean(err[low]**2)),rms_rest_um=np.sqrt(np.mean(err[~low]**2)),
                   inlens_masked_rms_um=np.std(np.where(mask,0.,primary)-truth))
        rows.append(row)
        print(d.name,det,{k: round(float(v),5) for k,v in list(row.items())[5:]},flush=True)
    # Reverse hybrid: SE2 stack + just the largest-WD InLens exposure.
    # Set the inferred substrate to the plane of largest WD, update image/WD together.
    masked = np.where(masks[0], 0., h)
    masked_wd = np.where(masks[0], np.float32(wds[-1]), wd)
    merged = np.where(masks[0], frames[1][-1], img)
    np.save(d/'hybrid_height_um.npy', masked)
    np.save(d/'hybrid_wd_mm.npy', masked_wd)
    Image.fromarray(merged).save(d/'hybrid.png')
    for row, mask in zip(rows, masks):
        row['se2_masked_rms_um'] = np.std(np.where(mask,0.,h)-truth)
    print('SE2 + one InLens, RMS', np.std(masked-truth),flush=True)
    dest=d/'dual_height_um.npy'
    if not dest.exists():
        np.save(dest,dual(frames,wds,logs[0]['window_px']))
    combined=np.std(np.load(dest)-truth)
    print('combined RMS',combined,flush=True)
    for row in rows:
        row['dual_rms_um']=combined
    with ZipFile(root/f"{meta['task']}_seed{meta['seed']}_SE2.zip",'w') as z:
        for file in ['meta.json']+[e['file'] for e in entries]:
            z.write(d/file,file)
    return rows


if __name__ == '__main__':
    thresholds = {}
    results = []
    for d in sorted(root.glob('S2-*_edmore_*')):
        if (d/'score.json').exists():
            results.extend(evaluate(d,thresholds))
    if results:
        with (root/'comparison.csv').open('w',newline='') as f:
            w=csv.DictWriter(f,fieldnames=results[0].keys())
            w.writeheader()
            w.writerows(results)
