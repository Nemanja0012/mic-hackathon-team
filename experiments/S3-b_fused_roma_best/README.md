# S3-b best model: RoMa on InLens, 24 pairs, loose filter

F 0.809, precision 0.833, recall 0.787, side recall 0.754, score 0.599 (practice seed 3, harness).

| Folder | Content |
|---|---|
| `results/` | the model `fused_roma_best.ply` (um), its `.npy`, two pictures, the full summary of all methods |
| `code/` | scripts for acquisition, RoMa matching, fusion and scoring |
| `code/data/S3-b_seed3_fine/` | 28 InLens frames, `meta.json`, practice truth (validation only), 24 RoMa match files |
| `mlm3/` | copy of the challenge library the scripts import |

## Rebuild the model from the saved matches

    ..\venv\Scripts\python run_best.py

## Run the whole pipeline again (from `code/`)

This overwrites the saved frames in `code/data/S3-b_seed3_fine`, so copy the folder first.

    $env:SCANRATE = "9"; $env:TAG = "_fine"
    ..\..\venv\Scripts\python acquire.py S3-b 3 harness 0,10,20,30,40,50,60 0,90,180,270
    Remove-Item data\S3-b_seed3_fine\roma\*.npz
    ..\..\venv\Scripts\python roma_all.py S3-b_seed3_fine 1
    cd ..; ..\venv\Scripts\python run_best.py

## Needed from outside this folder

- `..\venv` (Python 3.12 with numpy, scipy, opencv, torch, romatch and the other packages)
- `..\EDMORE` on branch `sem-3d-specimens`
- RoMa weights in the PyTorch cache of this user (downloaded on first use)

Mesh version: `results/fused_roma_best_mesh.ply` (Poisson, F 0.779; the point cloud scores higher, 0.809). Picture: `results/mesh.png`.
