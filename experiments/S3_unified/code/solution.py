"""Challenge 3.23, task S3 (all four samples): solve_s3(session, out_path) as the organisers call it.

1. acquisition: 5 kV InLens 512x384, tilts 0..60 deg in 10 deg steps x rotations 0/90/180/270 (28 views), one focus
   correction at 0 deg, stage metadata per frame (no truth is read)
2. RoMa dense matches between neighbouring tilts (GPU if there is one)
3. exact stage cameras -> triangulation -> multi-pair vote fusion; shape check; image sphere model or cloud sphere fill
   only where the data say spheres (see run_all.py for the rules); PLY in um, region frame

    python sem_3d_surface/evaluate.py --solution S3_unified/code/solution.py --task S3-d --seeds 3 --backend harness"""
import sys, os, json, time, tempfile
from pathlib import Path
import numpy as np
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE)); sys.path.insert(0, str(HERE.parent))

TILTS = (0, 10, 20, 30, 40, 50, 60)
ROTS = (0, 90, 180, 270)


def acquire(session, out):
    from mlm3.sem import grab, set_kv, image_angle_deg
    from mlm3.sem.score import S3_TASKS
    from scipy.ndimage import laplace, uniform_filter
    twin, T = session.twin, S3_TASKS[session.task]
    field = 1.3 * T["roi_um"]
    set_kv(twin, 5.0)
    twin.Set("DP_DETECTOR_TYPE", "InLens"); twin.Set("DP_IMAGE_STORE", "512 * 384")
    twin.Set("AP_MAG", 1003.4e-3 / (field * 1e-6))
    px = float(twin.Get("AP_PIXEL_SIZE", 0)[1]) * 1e6
    angle = image_angle_deg(twin)

    def sharp(im):
        f = uniform_filter(im.astype(float), 2)
        return float(np.mean(laplace(f) ** 2) / (f.mean() + 1))

    twin.Execute("CMD_SCANRATE5")
    session.goto_region(0)
    wd0 = float(twin.Get("AP_WD", 0)[1])
    centre = 0.0
    for half in (8.0, 2.0, 0.5):                     # coarse-to-fine focus at 0 deg, parabola through the best three
        d = centre + np.linspace(-half, half, 9)
        sh = []
        for x in d:
            twin.Set("AP_WD", wd0 + x * 1e-6); sh.append(sharp(grab(twin)))
        k = int(np.clip(np.argmax(sh), 1, len(sh) - 2))
        a, b, c = sh[k - 1], sh[k], sh[k + 1]
        centre = float(d[k] + np.clip(0.5 * (a - c) / (a - 2 * b + c), -1, 1) * (d[1] - d[0]))
    corr = centre * 1e-6
    twin.Execute("CMD_SCANRATE9")
    meta = dict(task=session.task, seed=session.seed, scanrate=9, kv=5.0, detector="InLens", store="512 * 384",
                field_um=field, pixel_um=px, image_angle_deg=angle, roi_um=list(session.roi_um),
                pivot_mm=list(session.pivot_mm()), focus_corr_m=corr, tau_nm=T["tau_nm"], roi_size_um=T["roi_um"], frames=[])
    for tilt in TILTS:
        for rot in ROTS:
            rise = session.goto_region(tilt, rot, wd_correction_m=corr)
            img = grab(twin)
            _, x, y, z, t_, r_, m_ = twin.GetStagePosition()
            name = "t%02d_r%03d" % (tilt, rot)
            np.save(out / (name + ".npy"), img)
            meta["frames"].append(dict(name=name, tilt_deg=tilt, rot_deg=rot, stage_x_mm=x * 1e3, stage_y_mm=y * 1e3,
                                       stage_z_mm=z * 1e3, stage_t_deg=t_, stage_r_deg=r_,
                                       wd_mm=float(twin.Get("AP_WD", 0)[1]) * 1e3, rise_um=rise,
                                       pixel_um=float(twin.Get("AP_PIXEL_SIZE", 0)[1]) * 1e6,
                                       image_angle_deg=image_angle_deg(twin), clock_s=session.clock_s))
    meta["total_clock_s"] = session.clock_s
    json.dump(meta, open(out / "meta.json", "w"), indent=1)
    return meta


def match(out, meta):
    import torch
    from PIL import Image
    from romatch import roma_outdoor
    dev = "cuda" if torch.cuda.is_available() else "cpu"
    torch.set_num_threads(os.cpu_count())
    (out / "roma").mkdir(exist_ok=True)
    for f in meta["frames"]:
        im = np.load(out / (f["name"] + ".npy"))
        Image.fromarray(np.stack([im] * 3, -1)).save(out / (f["name"] + ".png"))
    model = roma_outdoor(device=dev, coarse_res=420, upsample_res=(384, 512))
    model.sample_mode = "threshold"
    for r in ROTS:
        for t0, t1 in zip(TILTS[:-1], TILTS[1:]):
            a, b = "t%02d_r%03d" % (t0, r), "t%02d_r%03d" % (t1, r)
            warp, cert = model.match(str(out / (a + ".png")), str(out / (b + ".png")), device=dev)
            m, c = model.sample(warp, cert, num=40000)
            pA, pB = model.to_pixel_coordinates(m, 384, 512, 384, 512)
            np.savez_compressed(out / "roma" / ("%s__%s.npz" % (a, b)), pA=pA.cpu().numpy().astype(np.float32),
                                pB=pB.cpu().numpy().astype(np.float32), c=c.cpu().numpy().astype(np.float32))


def solve_s3(session, out_path):
    from pipeline import reconstruct
    from mlm3 import edmore; edmore.setup()
    from sem_twin import scene3d
    work = Path(tempfile.mkdtemp(prefix="s3_"))
    t0 = time.time()
    meta = acquire(session, work)
    print("acquired %d views, instrument %.0f s, wall %.0f s" % (len(meta["frames"]), session.clock_s, time.time() - t0), flush=True)
    match(work, meta)
    print("matched, wall %.0f s" % (time.time() - t0), flush=True)
    M, log, _, _, _ = reconstruct(work)
    scene3d.save_ply(str(out_path), M)
    print("model: %s, %d points, wall %.0f s" % (log["mode"], len(M), time.time() - t0), flush=True)
