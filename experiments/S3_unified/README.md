# S3: one reconstruction pipeline for all four samples

One code path for S3-a (SiO2 spheres), S3-b (MgO cubes), S3-c (Al2O3 fracture) and S3-d (polystyrene spheres with
silica). Every length is set from the sample's tolerance tau, region size and pixel size. The shape model is chosen
from the data alone; the practice truth is read only afterwards, to score and to draw what was recovered.

## Steps

1. **Acquisition:** 5 kV, InLens, 512 x 384, tilts 0 to 60 deg in 10 deg steps x rotations 0/90/180/270
   (28 views), one focus correction at 0 deg, stage metadata per frame. Instrument time 597 s.
2. **RoMa dense matches** between neighbouring tilts of each rotation (24 pairs).
3. **Triangulation** with the exact stage cameras, then **multi-pair vote fusion**. Vote cell = min(0.75 tau,
   1.7 pixels); a point needs 2 agreeing pairs.
4. **Shape check** (0.5 s): share of each view covered by near-perfect circles (Hough, quality 0.85).
   Below 6 % (cubes 0.000, fracture 0.026), no sphere fit is run and the fused cloud is the model.
5. **Image sphere model:** circles in all views, then centre triangulation, rim refinement with occlusion and
   completion of hidden spheres. Used if at least 8 spheres explain at least 50 % of the cloud.
6. **Otherwise cloud sphere fill:** spheres voted from the cloud normals. Visible sphere and substrate surface is
   added only where the cloud has no points, and only if the spheres explain at least 80 % of the cloud.
7. **Mesh:** exact sphere meshes for the sphere model, ball pivoting otherwise.

## Results (F-score; score = F / (1 + t / 1800 s))

| Sample | Chosen automatically | Model F | Mesh F | Score | Separate best F |
|---|---|---|---|---|---|
| S3-a seed 3 | image spheres | 0.937 | 0.937 | 0.704 | 0.938 |
| S3-b seed 3 | cloud, sphere fit skipped | 0.806 | 0.771 | 0.597 | 0.809 |
| S3-c seed 3 | cloud, sphere fit skipped | 0.945 | 0.934 | 0.710 | 0.947 |
| S3-d seed 3 | cloud + sphere fill | 0.889 | 0.825 | 0.667 | 0.898 |
| S3-a seed 4 (not used for tuning) | image spheres | 0.929 | 0.924 | 0.697 | 0.929 |
| S3-d seed 4 (not used for tuning) | cloud + sphere fill | 0.833 | 0.726 | 0.662 | not run |

All settings were chosen on seed 3. Seed 4 showed one fault, which was fixed: the circle check only looked for radii
up to 34 px and missed the larger S3-d seed 4 spheres.

**Organisers' evaluator:** `sem_3d_surface/evaluate.py` from the MLM3_Challenges repository ran `code/solution.py` on S3-b seed 3
with the truth guard on. It finished with score 0.607 (F 0.809) in 46 min on CPU; the limit is 1.5 h per seed.

## Files

- `code/solution.py`: `solve_s3(session, out_path)` for the final evaluation.
- `code/pipeline.py`: the reconstruction steps above.
- `code/run_all.py TASK [SEED] [DATA]`: the same reconstruction on saved data, plus mesh, scores and pictures.
- Helper modules: `fuse.py`, `image_spheres.py`, `cloud_spheres.py`, `surface.py`, `cams.py`.
- `results/<task>_seed<n>/`: `model.ply`, `mesh.ply`, `scores.json`, `model_and_coverage.png`, `mesh.png`.
- `results/comparison.png`: the four samples against the separate best methods.
- `results/seed5_SEMtwin/`, `results/seed6_SEMtwin/`: evaluator results of the timed SEM-twin runs; seed 6 also has
  pictures of each model (recovered vs missed surface) and of its mesh.
- `data/<task>_seed<n>_fine/`: the 28 tilt images (PNG, 512 x 384, InLens, 5 kV) of each run and `meta.json` with tilt,
  rotation, stage position, WD, pixel size and image angle per frame. The images come from the challenge's simulated
  GeminiSEM (harness / SEM twin), not from a physical instrument.

Not in git: the `.npy` copies of the images, matches, point clouds and meshes (size rules) and the `mlm3` library. To run: copy `mlm3/` and
`sem_3d_surface/evaluate.py` from the MLM3_Challenges repository into this folder, with the venv and `EDMORE` next to it:

```
python sem_3d_surface/evaluate.py --solution code/solution.py --task S3-d --seeds 6
python code/run_all.py S3-d 3
```

## Timed runs on the SEM twin (option A, the organisers' backend)

On option A the clock is wall time from the session start (only grabs count at their scan time), so computing inside
`solve_s3` counts as instrument time. Changes for that: the RoMa model is loaded at import (before the session opens);
every tilt pair is matched in a background thread while the stage moves on; on a CPU the matcher runs at lower
resolution (13 s instead of 32 s per pair; full resolution on a GPU). Also fixed: autofocus (smoothed gradient energy,
+-12 um search; the old measure was fooled by noise on S3-a seed 6) and the circle search (radius from 6 px, for the
small, densely packed spheres of S3-a seed 6). The cloud fill gate is 0.70 (tuned on seed 5).

| Task | Seed 5, old code: F / time / score | Seed 6, fast code (CPU): F / time / score |
|---|---|---|
| S3-a | 0.952 / 1137 s / 0.583 | 0.914 / 513 s / **0.712** |
| S3-b | 0.746 / 1046 s / 0.472 | 0.615 / 344 s / 0.516 |
| S3-c | 0.937 / 1107 s / 0.580 | 0.901 / 286 s / **0.777** |
| S3-d | 0.819 / 1128 s / 0.503 | 0.769 / 382 s / 0.634 |

All runs used the organisers' `evaluate.py` on this CPU-only PC; wall time per seed 7 to 13 min (limit 1.5 h).
S3-b and S3-d seed 6 ran before the autofocus and circle fixes (their focus was found correctly).
