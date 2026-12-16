# S3: 3-D models from SEM tilt series, all four tasks

Practice seed 3, in-process harness, 5 kV InLens, 28 views per task. Score = F x 1/(1 + t/1800 s).

| Task | Specimen | Method | F | Score | Folder |
|---|---|---|---|---|---|
| S3-a | SiO2 spheres | sphere fit (seed 4 also: F 0.929) | 0.938 | 0.704 | `S3-a_fused_roma_best` |
| S3-b | MgO cubes | RoMa matching | 0.809 | 0.599 | `S3-b_fused_roma_best` |
| S3-c | Al2O3 fracture | RoMa matching | 0.947 | 0.711 | `S3-c_best` |
| S3-d | pollen-like spheres | RoMa plus sphere fill | 0.898 | 0.674 | `S3-d_best` |

Settings were chosen on seed 3 (only S3-a was checked on another seed).

## What is not in git

Image frames, stage metadata, RoMa matches and point clouds or meshes (size rules), and the `mlm3` library.
To run a task: copy `mlm3/` from the `MLM3_Challenges` repo into the task folder, put a venv and `EDMORE`
(branch `sem-3d-specimens`) next to the task folder, then follow that folder's README, starting with acquisition.
S3-a was first built with RoMa; its best model now comes from `code/spheres.py`.
