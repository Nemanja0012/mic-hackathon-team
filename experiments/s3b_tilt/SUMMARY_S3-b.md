# S3-b: 3-D reconstruction of MgO cubes from SEM tilt series: full work summary

> **Running the code from this repo:** the scripts in this folder were written to sit in `s3_work/` inside a clone of `MLM3_Challenges` (they import `mlm3` from the parent folder). Copy them there before running. Data, models and graphs are not in git (size rules).

ML in Microscopy Hackathon 3, task 3.23, S3-b (`cubes`, 25 µm region of interest).

## 1. Result in short

| | |
|---|---|
| **Best method** | RoMa matching on InLens images, 24 pairs (10° steps), looser filter |
| **F-score** | **0.809** (precision 0.833, recall 0.787) |
| **Recall on cube sides** | 0.754 |
| **Chamfer distance** | 129 nm |
| **Instrument time** | 632 s |
| **Final score** | **0.599** |
| **Model file** | `fused_roma_best.ply` (point cloud, µm) |

All numbers are from **one practice seed (seed 3) on the in-process harness**. Settings were chosen by looking at that seed's truth score, so expect somewhat lower values on a new seed.

## 2. Task and scoring

- Reconstruct the specimen as a mesh or point cloud (PLY, OBJ or STL) in µm, x/y along the stage axes, z up.
- Truth: the surface as seen from tilts 0, 30 and 60° at eight rotations.
- Tolerance tau = 150 nm for S3-b.
- Precision = share of model points within tau of the truth. Recall = share of the truth within tau of the model. F = 2PR/(P+R).
- **Score = F × 1/(1 + t/1800 s)**, t = instrument time. Computer processing time does not count.

## 3. Setup

- Windows 11, 12 logical CPUs, 39.7 GB RAM, **no NVIDIA GPU**.
- Installed: Git 2.56.1, Python 3.12.10, a venv in `Hackathon\venv` (numpy, scipy, numba, opencv, scikit-image, matplotlib, open3d, torch CPU, romatch).
- Repos: `MLM3_Challenges` (task), `EDMORE` (branch `sem-3d-specimens`), `refs\NFH-SEM`, `refs\miop`.
- RoMa weights and PyTorch were downloaded with your approval.
- The EDMORE SEM twin server was not used. Everything ran on the challenge harness.

## 4. Data acquisition

Common settings: 5 kV, 512 × 384 pixels, field 32.5 µm (pixel 63.5 nm), one working-distance correction for all views, re-centred and refocused after every stage move. Tilt, rotation, stage position, WD, pixel size and image angle are saved in each `meta.json`.

| Set | Views | Detector | Scan rate | Instrument time | Use |
|---|---|---|---|---|---|
| `data\S3-b_seed3` | 20 (tilt 0–60 by 15°, 4 rotations) | InLens | 5 | 324 s | first tests (too noisy) |
| `data\S3-b_seed3_fine` | 28 (tilt 0–60 by 10°, 4 rotations) | InLens | 9 | 632 s | **main set** |
| `data\S3-b_seed3_lownoise` | 28 | InLens | 11 | 1012 s | noise test |
| `data\S3-b_seed3_absd` | 28 × 4 segments (A, B, C, D) | aBSD (BSE) | 9 | 1017 s | BSE test |
| `data\S3-b_seed3_absdsum` | 28 (mean of A–D) | aBSD | – | (same frames) | BSE matching |

**Geometry.** The cameras are scaled-orthographic and built from the stage metadata (`cams.py`). They reproduce the true pixel positions with 0.0000 px error, so no camera estimation is needed.

## 5. Methods, in the order tried

### 5.1 Early probe
Four views with **true heights** (practice only) on S3-a scored F 0.923 (precision 0.98, recall 0.87). This showed that estimating heights from images is the hard part.

### 5.2 Sparse features (SIFT)
SIFT matches triangulated with the known cameras, for corners and edges first. About 200–250 points, about half correct. Matching between tilted SEM views is weak.

### 5.3 Plane-sweep multi-view stereo (own matcher)
Height sweep with zero-mean normalised cross-correlation (ZNCC), semi-global smoothing (P1 = 0.4, P2 = 6), depth maps fused with a multi-view agreement check.

| Variant | F | Precision | Recall |
|---|---|---|---|
| ≥2 views agree, 0.2 µm (`fused_v1.ply`) | 0.650 | 0.684 | 0.619 |
| ≥1 view | 0.648 | | |
| ≥3 views, 0.2 µm | 0.641 | 0.730 | 0.571 |
| ≥3 views, 0.12 µm | 0.637 | | |
| ≥4 views, 0.15 µm | 0.626 | | |
| Low-noise frames (`fused_ln.ply`) | 0.659 | 0.700 | 0.623 |

Side recall was only 0.455. Share of pixels within 0.15 µm per view: 62 % at 0° tilt, 50 % at 30°, 43 % at 50°.

**Why it was limited:** the same surface looks different from different tilts. Even noise-free images correlate only 0.54 at 15° apart and 0.22 at 30°. Lower noise barely helped, and blurring the images made matching worse.

### 5.4 Surface meshing
| Method | F | Notes |
|---|---|---|
| Signed-distance fusion (idea from NFH-SEM) + marching cubes | 0.422–0.584 | noisy depths leave floating surfaces |
| Poisson surface (idea from Miop, Open3D) | 0.583 | precision 0.539, recall 0.635 |

**Reference ceiling:** perfect depths from the same 28 views give F 0.966 (precision 0.946, recall 0.986). The viewpoints are good enough; the limit is matching.

### 5.5 RoMa dense matching (from the Miop repo): the breakthrough
RoMa is a learned dense matcher. Each image pair gives matches, which are triangulated with the exact cameras. A point is kept if its reprojection error and certainty pass, it lies inside the region, and enough pairs agree in the same cell.

Single-pair accuracy (test):

| Pair | Within 150 nm | Within 300 nm | Median error |
|---|---|---|---|
| 0° ↔ 10° | 61 % | 85 % | 110 nm |
| 30° ↔ 40° | 64 % | 82 % | 95 nm |
| 50° ↔ 60° | 58 % | 76 % | 112 nm |
| 60°, rotations 90° apart | 1 % (92 matches) | – | – |

**Problem solved:** the first full run crashed, because RoMa's density balancing tried to allocate about 200 GB. Turning it off and using 40,000 matches per pair fixed it (about 30 s per pair).

Results (filter written as: reprojection px / certainty / pairs / cell µm):

| Variant | F | Precision | Recall | Side recall |
|---|---|---|---|---|
| **24 pairs, 1.0/0.1/2/0.15 (best)** | **0.809** | 0.833 | 0.787 | 0.754 |
| 24 pairs, 0.7/0.3/2/0.1 (v1, `fused_roma.ply`) | 0.806 | 0.887 | 0.738 | 0.652 |
| 24 pairs, 0.7/0.3/1/0.1 | 0.780 | 0.725 | 0.843 | 0.882 |
| 24 pairs, 1.5/0.1/1/0.1 | 0.776 | 0.720 | 0.842 | 0.883 |
| 44 pairs (10° + 20°), strict (v2, `fused_roma_v2.ply`) | 0.802 | 0.842 | 0.765 | 0.741 |
| 44 pairs, loose | 0.790 | 0.780 | 0.801 | 0.808 |
| 44 pairs, 3 pairs agree | 0.794 | 0.837 | 0.756 | 0.713 |

Note: v2 was first presented as the recommended model. A later re-check showed the 24-pair loose filter beats it on both F and side recall.

### 5.6 Attempts to improve the RoMa cloud

| Attempt | F | Side recall | Outcome |
|---|---|---|---|
| Only 20° pairs, strict | 0.751 | 0.496 | wider angle did not help |
| Only 20° pairs, loose | 0.761 | 0.593 | |
| Average points per 0.1 µm cell (strict) | 0.804 | 0.717 | no real gain |
| Average points per 0.1 µm cell (loose) | 0.753 | 0.804 | precision drops |
| Floater filter, 0.15 µm / 8 neighbours | 0.788 | 0.698 | removes sparse sides too |
| Floater filter, stronger settings | 0.683–0.758 | 0.343–0.560 | worse |
| Union with plane-sweep cloud | 0.692–0.737 | 0.764–0.772 | adds noise |

### 5.7 Adding the BSE detector (aBSD)
The four backscatter segments each see the surface from their own side. Segments A and C were almost uncorrelated, and the BSE sum correlated only 0.39 with InLens, so it carries different information. The summed BSE images were matched with RoMa (44 pairs).

| Variant | F | Precision | Recall | Side recall |
|---|---|---|---|---|
| BSE only | 0.291 | 0.290 | 0.293 | 0.661 |
| InLens + BSE pooled, 2 pairs agree | 0.766 | 0.748 | 0.785 | 0.822 |
| InLens + BSE pooled, 3 pairs | 0.781 | 0.832 | 0.736 | 0.707 |
| InLens + BSE pooled, 3 pairs, loose | 0.760 | 0.732 | 0.790 | 0.808 |
| BSE used only to check InLens points, 0.08 µm | 0.786 | 0.818 | 0.755 | 0.786 |
| Same, 0.12 µm | 0.779 | 0.772 | 0.787 | 0.836 |
| Same, 0.20 µm | 0.768 | 0.731 | 0.809 | 0.872 |

**Conclusion:** BSE matching did not improve F. A likely reason (not tested) is that BSE contrast depends on the slope towards each segment, so features seem to move between views. The extra time also lowers the score: 1649 s in total (factor 0.52) against 632 s (factor 0.74). One summed BSE frame per pose, in the same visit as InLens, would be about 780 s (estimate, not run).

## 6. All main results in one table

| Method | F | Precision | Recall | Side recall | Time (s) | Score |
|---|---|---|---|---|---|---|
| RoMa 24 pairs, loose **(best)** | 0.809 | 0.833 | 0.787 | 0.754 | 632 | 0.599 |
| RoMa 24 pairs, strict | 0.806 | 0.887 | 0.738 | 0.652 | 632 | 0.597 |
| RoMa 44 pairs, strict | 0.802 | 0.842 | 0.765 | 0.741 | 632 | 0.593 |
| RoMa 44 pairs, loose | 0.790 | 0.780 | 0.801 | 0.808 | 632 | 0.585 |
| RoMa 24 pairs, 1 pair enough | 0.780 | 0.725 | 0.843 | 0.882 | 632 | 0.577 |
| InLens + BSE as check | 0.786 | 0.818 | 0.755 | 0.786 | 1649 | 0.410 |
| InLens + BSE pooled | 0.781 | 0.832 | 0.736 | 0.707 | 1649 | 0.408 |
| BSE only | 0.291 | 0.290 | 0.293 | 0.661 | 1017 | 0.186 |
| Plane sweep (first model) | 0.650 | 0.684 | 0.619 | 0.455 | 632 | 0.481 |
| Plane sweep, low noise | 0.659 | 0.700 | 0.623 | 0.461 | 1012 | 0.422 |
| Signed-distance mesh | 0.584 | – | – | – | 632 | 0.432 |
| Poisson mesh | 0.583 | 0.539 | 0.635 | – | 632 | 0.431 |

Recall by surface orientation:

| Model | Top-facing (38 % of truth) | Inclined (12 %) | Steep/side (50 %) | Ground* |
|---|---|---|---|---|
| Plane sweep, first model | 0.885 | 0.929 | 0.455 | 0.689 |
| RoMa v1 | 0.856 | 0.934 | 0.652 | 0.617 |

*Ground (z < 0.3 µm, 18 %) overlaps the other three groups.

## 7. Graphs (folder `graphs\`)

1. `1_method_comparison.png`: F, side recall and score per method.
2. `2_precision_recall.png`: precision against recall.
3. `3_best_model_3D.png`: best model from the top and two oblique views.
4. `4_recovered_vs_missed.png`: true surface, recovered or missed (first model and best model). Its percentages (67 %, 83 %) come from a simple nearest-point check and are a little higher than the table's recall.

## 8. What was not done

- **NFH-SEM itself was not run.** It needs an NVIDIA GPU, CUDA libraries and Metashape depth maps. Only its idea of signed-distance fusion was re-implemented.
- **Miop's full pipeline was not run.** Its matcher (RoMa) and its Poisson surface idea were used with our own exact cameras.
- **Shape from shading with the four BSE segments**: the usual way to use them, and the most promising next step for the cube sides.
- Other seeds, other S3 specimens, and the real EDMORE twin with stage errors.
- The best model is a point cloud, not a surface mesh.
- Faces that no view can see (undersides, hidden contact faces) cannot be recovered.

## 9. Suggested next steps

1. Check the best settings on two or three new seeds.
2. Cut instrument time: fewer views or a faster scan, keeping F.
3. Try BSE shape from shading to fill in the sides.
4. Mesh the best cloud and compare the score.

## 10. Files (in `s3_work\`)

**Models**
- `fused_roma_best.ply`: best model
- `fused_roma.ply` (v1), `fused_roma_v2.ply` (v2)
- `fused_v1.ply`, `fused_ln.ply`: plane sweep
- `mesh_tsdf_v1.ply`, `poisson_v1.ply`: meshes
- `ceiling28.ply`: reference made with true depths, not a reconstruction

**Scripts**
- Acquisition: `acquire.py`, `acquire_absd.py`
- Cameras: `cams.py` (check: `check_cams.py`)
- Sparse: `sparse.py`
- Plane sweep: `mvs.py`, `run_dense.py`, `fuse.py`
- RoMa: `roma_all.py`, `fuse_roma.py`
- Meshes: `tsdf.py`, `poisson_miop.py`
- Scoring and analysis: `score_ply.py`, `diag_recall.py`, `evalutil.py`, `ofilter.py`, `graphs.py`

**Reports:** `comparison_S3-b.md`, this file.

The folder also holds many temporary clouds from parameter tests (`t.*`, `u_*`, `v_*`, `f_*`, `m_*`, `of.*`, `base.*`, `in1.*`, `bse1.*`, `r44.*`). They take a lot of disk space and are not needed for the results. Nothing was deleted.

## 11. Reproduce the best model (PowerShell, from `s3_work\`)

```powershell
$env:EDMORE = "C:\path\to\EDMORE"
```

Acquire the 28 InLens views:

```powershell
$env:SCANRATE = "9"; $env:TAG = "_fine"; ..\..\venv\Scripts\python acquire.py S3-b 3 harness 0,10,20,30,40,50,60 0,90,180,270
```

Match adjacent tilts with RoMa (about 13 minutes):

```powershell
..\..\venv\Scripts\python roma_all.py S3-b_seed3_fine 1
```

Triangulate and fuse:

```powershell
$env:MAXDT = "10"; $env:AVG = "0"; ..\..\venv\Scripts\python fuse_roma.py S3-b_seed3_fine fused_roma_best.ply 1.0 0.1 2 0.15
```

Score:

```powershell
..\..\venv\Scripts\python score_ply.py fused_roma_best.ply
```

The scorer prints `time_s` 0 because it opens a new session. Apply the time factor using the time in `meta.json`.
