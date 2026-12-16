# S3 (3-D surfaces) with RoMa matching: capture, reconstruct, score

Packed from the Ubuntu S3 work and added to the repo by Petar (reconstruction). Method and most code are from Teodora's branch `teodora/s3b-tilt-series`; the scripts here keep a few Linux home paths (`~/s3_work_teo`, a scratchpad path for the RoMa env, `plane_fill.py` output path) that must be set for your machine before running. Not integrated with `reconstruction/s3.py`.


Method from Teodora's branch `teodora/s3b-tilt-series` (experiments/s3b_tilt: RoMa dense matching of adjacent tilts, exact
scaled-orthographic cameras, voxel vote filter). We reproduced it on the harness AND on the real EDMORE twin (port 8400) for
S3-a/b/c/d, shortened the capture, and added a substrate plane fill. Nothing here uses truth to reconstruct; truth is used only
to score practice seeds (<1000).

## Pipeline (per task and seed)
1. Capture (`acquire.py`): 5 kV InLens, 512x384, field = 1.3 x ROI, scan rate 9, one focus correction at 0 deg.
   Tilts 0,10,...,60 at rotations 0 and 180 (14 views). ORDER=rot = one rotation at a time, tilts snaking up then down.
   `python acquire.py TASK SEED edmore 0,10,20,30,40,50,60 0,180` with env ORDER=rot SCANRATE=9 TAG=_tw (needs twin on 8400;
   it stops if the session falls back to the harness).
2. Match (`roma_all.py DATASET 1`): RoMa on adjacent-tilt pairs (10 deg) at each rotation, 40000 matches, CPU, 512x384.
   Needs the RoMa env (romatch, torch CPU, loguru). Setting that avoids the OOM: `sample_mode="threshold"`, `use_custom_corr=False`.
3. Fuse (`fuse_roma.py DATASET out.ply 1.0 0.1 2 TAU`): triangulate, keep points with reprojection error < 1 px, certainty > 0.1,
   >= 2 pairs agreeing in a vote cell of TAU. Env: MAXDT=10 AVG=0 CELL=TAU/3 ZLO=-0.15*relief ZHI=1.3*relief
   (relief um: S3-a 0.6, S3-b 10, S3-c 6, S3-d 1.2; TAU um: 0.015, 0.15, 0.08, 0.02).
4. Plane fill (`plane_fill.py`, S3-b and S3-d only): add a flat plane at z=0 (nominal substrate) on a TAU*0.8 grid, only where the
   model has no surface within 0.15*TAU in xy above z0+TAU. Hurts S3-a, not applicable to S3-c.
5. Score: `score_ply.py model.ply TASK SEED` (practice seeds). final = F / (1 + t/1800), t = capture clock (meta.json total_clock_s).

## Instrument time model (measured)
~8 s per view, +14 s per 90 deg rotation, +28 s per 180 deg rotation. The alternating order (rot 0,180,0,180,...) costs 343 s for
10 views; rotation-by-rotation snaking costs 115 s. 14 views at 2 rotations: 146 s on the harness, 84 s on the twin.

## Results (final score; old = our earlier plane-sweep stereo)
Twin, 14 views, 2 rotations (tw_results.txt):
| task seed | old | RoMa | RoMa + plane fill |
| S3-b 3 | 0.114 | 0.682 | 0.723 |
| S3-b 1 | 0.304 | 0.677 | 0.742 |
| S3-b 2 | 0.288 | 0.656 | 0.723 |
| S3-d 3 | 0.528 | 0.755 | 0.799 |
| S3-c 3 | 0.623 | 0.784 | - |
| S3-a 3 | 0.389 | 0.514 | - (fill hurts) |
Harness numbers for seeds 1, 2, 3 of every task are in results/. Twin and harness agree within about 0.03.

## Findings
- Rotation costs far more clock than tilt; two rotations beat four after the time penalty (S3-b: 4 rotations F 0.81 but time 268 s).
- Tilts up to 60 beat up to 40 (S3-d consistently; S3-c about equal).
- Filter settings (votes 3-4, reprojection 0.7, cell size) change F by < 0.01.
- Weak spot: S3-a (tau 15 nm = 3 px), precision 0.37-0.50.

## Caveats
Scores use practice seeds (truth) and our scorer; the official scorer/time factor on a twin session was not checked. Seeds >= 1000 can't be verified.
Source files are Teodora's with small edits (port 8400 + harness-fallback guard, ORDER option, ZLO/ZHI/ROTS/TMAX filters in fuse_roma.py).
Run from a checkout where `mlm3` and EDMORE are importable (PYTHONPATH=MLM3_Challenges:EDMORE:EDMORE/vendor/sem-twin).
