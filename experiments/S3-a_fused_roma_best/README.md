# S3-a model: sphere fit across 28 InLens views

SiO2 spheres (some Au cores), 2 um region, tau = 15 nm, in-process harness, 5 kV InLens.

| Model | Seed | F | precision | recall | score (with time) |
|---|---|---|---|---|---|
| `spheres_model.ply` (points) | 3 | 0.938 | 0.935 | 0.941 | 0.704 |
| `spheres_mesh.ply` (triangle mesh) | 3 | 0.937 | 0.925 | 0.949 | 0.704 |
| points, same code on a new specimen | 4 | 0.929 | 0.907 | 0.953 | 0.698 |
| earlier RoMa point cloud `fused_roma_best.ply` | 3 | 0.570 | 0.475 | 0.714 | 0.428 |

Instrument time 597 s. Seed 3 was used to develop the method; seed 4 was run once, unchanged.

## Method (`code/spheres.py`)

1. Find circles in every view (Hough), measure the outer rim.
2. Triangulate sphere centres with the exact cameras (votes across views).
3. Refine centre and radius on the rim in all views, ignoring parts covered by other spheres.
4. Search the two sphere layers for spheres hidden under others.
5. Add a flat substrate; keep only surface visible from tilts 0/30/60 deg and 8 rotations (the scored directions).

It uses images and stage metadata only, no truth. It assumes spheres on a flat substrate, so it does not
transfer to S3-b, S3-c or other shapes. Gold cores are not detected.

## Run (from this folder)

    ..\venv\Scripts\python run_best.py

New specimen (from `code/`):

    $env:SCANRATE = "9"; $env:TAG = "_fine"
    ..\..\venv\Scripts\python acquire.py S3-a 4 harness 0,10,20,30,40,50,60 0,90,180,270
    ..\..\venv\Scripts\python spheres.py S3-a_seed4_fine ..\results\seed4_check\spheres_model.ply

RoMa is not needed for this model. Needs `..\venv` and `..\EDMORE` (branch `sem-3d-specimens`).
