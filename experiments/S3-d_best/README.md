# S3-d model: RoMa on InLens, gaps filled with fitted spheres

Polystyrene spheres (0.5-0.9 um) covered with small silica spheres, 3 um region, tau = 20 nm.
Practice seed 3, in-process harness, 5 kV InLens, 28 views, instrument time 597 s.

| Model | F | precision | recall | score (with time) |
|---|---|---|---|---|
| `filled_model.ply` (best) | 0.898 | 0.882 | 0.914 | 0.674 |
| `roma_model.ply` (measured points only) | 0.867 | 0.913 | 0.826 | 0.651 |
| `filled_mesh.ply` (triangle mesh) | 0.828 | 0.800 | 0.857 | 0.622 |

The fill (44 spheres and a flat substrate) is an assumption about shape where no point was measured.
Settings were chosen on seed 3 and not tested on another seed.

## Run (from this folder)

    ..\venv\Scripts\python run_best.py

Whole pipeline again (from `code/`, overwrites the saved frames):

    $env:SCANRATE = "9"; $env:TAG = "_fine"
    ..\..\venv\Scripts\python acquire.py S3-d 3 harness 0,10,20,30,40,50,60 0,90,180,270
    Remove-Item data\S3-d_seed3_fine\roma\*.npz
    ..\..\venv\Scripts\python roma_all.py S3-d_seed3_fine 1
    cd ..; ..\venv\Scripts\python run_best.py

Needs `..\venv`, `..\EDMORE` (branch `sem-3d-specimens`) and the RoMa weights in the PyTorch cache.
