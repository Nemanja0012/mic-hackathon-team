# S3-c model: RoMa on InLens (same method as S3-b)

Fracture surface of polycrystalline Al2O3, 10 um region, tau = 80 nm. Practice seed 3, in-process harness,
5 kV InLens, 28 views, instrument time 597 s.

| Model | F | precision | recall | score (with time) |
|---|---|---|---|---|
| `roma_model.ply` (points, best) | 0.947 | 0.969 | 0.926 | 0.711 |
| `mesh.ply` (ball pivoting, has small holes) | 0.946 | 0.967 | 0.926 | 0.710 |
| `mesh_solid.ply` (height grid, no holes, for viewing) | 0.891 | 0.920 | 0.864 | 0.669 |

Changes from S3-b: vote cell 0.035 um, point cell 0.027 um, height limits -5 to 12 um (the surface goes
below zero). No sphere fill. Settings were chosen on seed 3 and not tested on another seed.

## Run (from this folder)

    ..\venv\Scripts\python run_best.py

Whole pipeline again (from `code/`, overwrites the saved frames):

    $env:SCANRATE = "9"; $env:TAG = "_fine"
    ..\..\venv\Scripts\python acquire.py S3-c 3 harness 0,10,20,30,40,50,60 0,90,180,270
    Remove-Item data\S3-c_seed3_fine\roma\*.npz
    ..\..\venv\Scripts\python roma_all.py S3-c_seed3_fine 1
    cd ..; ..\venv\Scripts\python run_best.py

Needs `..\venv`, `..\EDMORE` (branch `sem-3d-specimens`) and the RoMa weights in the PyTorch cache.
