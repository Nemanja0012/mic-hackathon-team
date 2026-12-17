"""Challenge 3.23, S2-c / S2-d (silk paper): S2_PRODUCTION_V1 as a hand-in solution.

Pipeline (frozen, trained offline on practice seeds < 1000; nothing is trained here):
  1. P2 acquisition (16 frames): aperture 20 um reference (InLens, SE2, aBSD A-D) + aperture 120 um InLens / SE2 at 5 heights.
  2. Features (dual-aperture classical depth, raw focus stack, fine-scale / one-sided), HGB-Big + high-frequency residual HGB -> relative height map.
  3. Absolute WD from the acquired frames (classical absolute estimate minus a fixed, training-derived bias).
  4. Aperture-20 InLens focus stack at K unique WDs spanning the predicted height range; every pixel is taken from the
     ACQUIRED frame whose WD is nearest to its predicted height; the WD reported for a pixel is that frame's WD.
No truth, no TwinTruth / last_truth / TwinSet / TwinRandomize / session.sem.  Only SmartSEM calls on session.twin.
Environment variable S2_FINAL_STORE: "1024" (validated, default) or "2048" (stack grabbed at the task's 2048 x 1536 store,
height / WD maps upsampled).
"""
import os, sys, time, json, pickle, tempfile
import numpy as np, cv2
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(HERE, "v1lib"))
from mlm3.sem import grab
from mlm3.sem.score import S2_TASKS

PITCH = {"S2-c": 30.0, "S2-d": 4.0}      # um between unique stack WDs
BIAS = {"S2-c": 1.58, "S2-d": 1.45}      # um, training-derived absolute-height bias (practice seeds)
PX = {"S2-c": 0.19598, "S2-d": 0.04899}  # um / pixel of the 1024 x 768 store
HS = [-30, 2, 30, 58, 90]; REF = 30
_MODELS = {}


def _bundle(task):
    if task not in _MODELS:
        with open(os.path.join(HERE, "weights", "models_prod_%s.pkl" % task), "rb") as f: _MODELS[task] = pickle.load(f)
    return _MODELS[task]


def solve_s2(session):
    twin, task, seed = session.twin, session.task, session.seed
    if task not in ("S2-c", "S2-d"): raise ValueError("this solution covers S2-c and S2-d")
    final_store = os.environ.get("S2_FINAL_STORE", "1024")
    mag = S2_TASKS[task]["mag"]; g = lambda n: twin.Get(n, 0)[1]
    work = tempfile.mkdtemp(prefix="s2v1_"); d = os.path.join(work, "live", "%s_seed%d" % (task, seed)); os.makedirs(d)
    for sub in ("features", "features_raw", "features_fine"): os.makedirs(os.path.join(work, "sprint", sub))
    twin.Set("AP_STIG_X", 0.0); twin.Set("AP_STIG_Y", 0.0); twin.Set("AP_BRIGHTNESS", 50.0); twin.Set("AP_CONTRAST", 50.0)
    twin.Execute("CMD_SCANRATE5"); twin.Set("DP_IMAGE_STORE", "1024 * 768"); twin.Set("AP_MAG", mag)
    wd0 = float(g("AP_WD")); frames = []
    start = dict(kv=float(g("AP_ACTUALKV")) / 1e3, mag=float(g("AP_MAG")), aperture_index_at_start=g("DP_APERTURE"), pixel_m=float(g("AP_PIXEL_SIZE")), wd0_m=wd0)

    def cap(det, seg, h, name, save=True):
        twin.Set("DP_DETECTOR_TYPE", det)
        if seg: twin.Set("DP_ABSD_SEGMENT", seg)
        twin.Set("AP_WD", wd0 - h * 1e-6); twin.Set("AP_MAG", mag); c0 = float(session.clock_s); im = grab(twin)
        if save: np.save(os.path.join(d, name + ".npy"), im)
        frames.append(dict(name=name, det=det, seg=seg, h_um=h, aperture_um=float(g("AP_APERTURESIZE")) * 1e6, iprobe_pA=float(g("AP_IPROBE")) * 1e12,
                           alpha_mrad=float(g("AP_TWIN_ALPHA")) * 1e3, kv=float(g("AP_ACTUALKV")) / 1e3, mag=float(g("AP_MAG")), pixel_m=float(g("AP_PIXEL_SIZE")),
                           wd_m=float(g("AP_WD")), frame_clock_s=float(session.clock_s) - c0, clock_s=float(session.clock_s)))
        return im

    twin.Set("DP_APERTURE", 0); twin.Set("AP_IPROBE", 11.3557e-9); twin.Set("AP_MAG", mag)      # 20 um
    for det in ("InLens", "SE2"): cap(det, None, REF, "ap20_%s_h%+d" % (det, REF))
    for sg in "ABCD": cap("aBSD", sg, REF, "ap20_absd%s_h%+d" % (sg, REF))
    twin.Set("DP_APERTURE", 6); twin.Set("AP_IPROBE", 11.3557e-9); twin.Set("AP_MAG", mag)       # 120 um
    for det in ("InLens", "SE2"):
        for h in HS: cap(det, None, h, "ap120_%s_h%+d" % (det, h))
    twin.Set("DP_APERTURE", 0); twin.Set("AP_IPROBE", 11.3557e-9); twin.Set("AP_MAG", mag)
    json.dump(dict(task=task, seed=seed, protocol="P2-live", heights=HS, ref_h=REF, start=start, frames=frames), open(os.path.join(d, "capture.json"), "w"), default=float)
    import e21lib; e21lib.B = work + os.sep; import prodlib
    B = _bundle(task); rootd = os.path.join(work, "live") + os.sep
    prodlib.build_features(task, seed, rootd, os.path.join(work, "sprint", "features") + os.sep)
    e21lib.raw_build(task, seed, force=True); e21lib.fine_build(task, seed, force=True)
    X, nm, cl, absm = prodlib.assemble(task, seed, None, prodlib.feats.FDIR)
    keep = [i for i, n in enumerate(nm) if not n.startswith("fou_")]; X = X[keep]; assert [nm[i] for i in keep] == B["names"]
    pred = lambda m, A: np.concatenate([m.predict(A[i:i + 150000].astype(np.float32)) for i in range(0, A.shape[0], 150000)])
    Xr = X.reshape(X.shape[0], -1).T; pb = (pred(B["big"], Xr).reshape(cl.shape) + cl).astype(np.float32)
    XF = np.concatenate([X, prodlib.derived(cl, pb, PX[task])], 0).astype(np.float16)
    hp = pb + pred(B["res"], XF.reshape(XF.shape[0], -1).T).reshape(cl.shape); hp = hp - hp.mean(); habs = absm - BIAS[task] + hp
    lo, hi = np.percentile(habs, [0.2, 99.8]); pitch = PITCH[task]; K = max(1, int(np.ceil((hi - lo) / pitch)) + 1)
    pos = np.linspace(lo, hi, K) if K > 1 else np.array([0.5 * (lo + hi)])
    if final_store == "2048":
        twin.Set("DP_IMAGE_STORE", "2048 * 1536"); twin.Set("AP_MAG", mag)
    stack = [np.asarray(cap("InLens", None, float(h), "ap20stk_%02d" % k, save=False)) for k, h in enumerate(pos)]
    if final_store == "2048":
        hp = cv2.resize(hp.astype(np.float32), (stack[0].shape[1], stack[0].shape[0]), interpolation=cv2.INTER_LINEAR)
        habs = cv2.resize(habs.astype(np.float32), (stack[0].shape[1], stack[0].shape[0]), interpolation=cv2.INTER_LINEAR)
    idx = np.abs(habs[..., None] - pos[None, None, :]).argmin(-1)
    wd_mm = (wd0 - pos[idx] * 1e-6) * 1e3                                       # WD (mm) of the frame each pixel is taken from
    image = np.take_along_axis(np.stack(stack), idx[None], 0)[0]
    try: import shutil; shutil.rmtree(work, ignore_errors=True)
    except Exception: pass
    return dict(image=image.astype(np.uint8), focus_wd_mm=wd_mm, height_um=hp.astype(np.float32))      # last grabbed frame = the task field at aperture 20 um
