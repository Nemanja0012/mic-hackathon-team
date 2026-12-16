# Experiment log

One row per run. Everyone adds rows. This is the raw material for the paper, so be honest and exact.

| Date and time (UTC) | Who | Task | Method and settings | Seeds | Score | Instrument time (s) | Notes |
|---|---|---|---|---|---|---|---|
| 2026-12-15 | Bojana | S2-a | Baseline: focus stack, step = 1.0 x DOF, 5 frames, sharpest frame per pixel (fallback fusion in run_s2.py). Harness | 3 | 0.0501 | 33 | In focus 0.948, height RMS 1693 nm. Command: `python -m acquisition.run_s2 S2-a 3 harness` |
| 2026-12-15 | Bojana | S2-b | Same, 8 frames. Harness | 3 | 0.0024 | 50 | In focus 0.096, height RMS 3640 nm. Cause found later: the stack range missed the hidden WD read-back offset (about 4 um), not the step size |
| 2026-12-15 | Bojana | S2-c | Same, 4 frames. Harness | 3 | 0.0028 | 28 | In focus 0.733, height RMS 24577 nm. Height error dominates |
| 2026-12-15 | Bojana | S2-d | Same, 13 frames. Harness | 3 | 0.0016 | 77 | In focus 0.420, height RMS 22550 nm. Height error dominates |
| 2026-12-15 | Bojana | S2-a | Adaptive stack (coarse 1.5 x DOF over a wide prior range, then filled to 1.0 x DOF over the range where the images peak), window 25, median 15, confidence-weighted smoothing. Harness | 3 | 0.0791 | 44 | 7 frames, in focus 0.965, height RMS 1036 nm. `python -m acquisition.run_s2 S2-a 3 harness`. Seed 3 was used for tuning |
| 2026-12-15 | Bojana | S2-b | Same | 3 | 0.0690 | 77 | 13 frames, in focus 0.936, height RMS 1103 nm. The prior range is wide (+-14 um), so the coarse pass is costly here |
| 2026-12-15 | Bojana | S2-c | Adaptive, window 61, median 61, no confidence smoothing | 3 | 0.0046 | 28 | 4 frames, in focus 0.787, height RMS 16192 nm |
| 2026-12-15 | Bojana | S2-d | Same as S2-c | 3 | 0.0040 | 88 | 15 frames, in focus 0.685, height RMS 14859 nm |
| 2026-12-15 | Bojana | S2-b/c/d | Offline study on dense stacks (step 0.33 x DOF, 14 / 11 / 31 frames), subsampled to 1.0 x DOF | 3 | see notes | n/a | Height RMS stays 14 to 16 um on paper even with 31 frames, so it is not a step-size problem. Larger windows and median filters help (S2-c: 23.8 to 15.5 um). Smoothing the focus measure harder (Gaussian, DoG) is worse. Mean of S2-a to S2-d: 0.0142 before, 0.0391 after |

| 2026-12-15 | Bojana | S2-a | Detector study: SE2 alone / both (InLens stack, then SE2 at the same WDs, focus from summed sharpness). Harness | 3 | SE2 0.1103, both 0.1018 | 50 / 84 | SE2: in focus 0.971, RMS 713 nm. Both: 0.981, 745 nm (InLens alone 0.0791). `python -m acquisition.run_s2 S2-a 3 harness SE2` (or InLens, both). SE2 wins here, the second stack costs more than it gains |
| 2026-12-15 | Bojana | S2-b | Same detector study | 3 | SE2 0.0581, both 0.0809 | 77 / 150 | Both: in focus 0.955, RMS 845 nm. SE2 alone: 0.932, 1320 nm. InLens alone 0.0690. Fused map beats both single maps (1103 / 1320 nm) |
| 2026-12-15 | Bojana | S2-c | Same detector study | 3 | SE2 0.0049, both 0.0047 | 28 / 51 | All three within noise (RMS 15.6 to 16.2 um). Not worth a second stack |
| 2026-12-15 | Bojana | S2-d | Same detector study | 3 | SE2 0.0033, both 0.0048 | 94 / 171 | Both: in focus 0.791, RMS 12701 nm. InLens alone 0.0040. Fusion helps most here |
| 2026-12-15 | Bojana | S2-a to S2-d | Detector summary | 3 | see notes | n/a | Best choice by score: S2-a SE2, S2-b both, S2-c SE2 (tie), S2-d both. SE2 alone is +40% on S2-a and -16% on S2-b/-17% on S2-d vs InLens, so no detector wins everywhere. Single seed, tuned on seed 3: not FINAL |
| 2026-12-15 | Claude (bench v0, for Boris) | S2-a | Bench: `s2_stack_baseline`, same code as the row above, through the instrument proxy. Harness | 3 | 0.0501 | 33.4 | Equals `python -m acquisition.run_s2 S2-a 3 harness` (0.050088 both ways). Command: `python -m bench.run --solver s2_stack_baseline --tasks S2-a --seeds smoke` |
| 2026-12-15 | Claude (bench v0, for Boris) | S3-d | Bench: `s3_topview_baseline`, 0 deg top view, 7 coarse + 9 fine frames (1024 x 768), 60 um aperture, parabola on sharpness, `heightmap_mesh`. Harness | 3 | 0.1231 | 19.2 | F 0.124, P 0.096, R 0.175, tau 20 nm; wall 141 s. First S3 number, not tuned. Command: `python -m bench.run --solver s3_topview_baseline --tasks S3-d --seeds smoke` |
| 2026-12-15 | Petar | S2-a | Own estimator: band-pass (DoG sigma 1, window 15) focus energy, Gaussian peak fit, edge-aware smoothing of the height map (lam 20, sigma_i 50). 6 frames, step 2.79 um (0.5 x DOF), detector brightness 46, contrast 46. Live twin | 3 | 0.157 | 32.8 | In focus 1.00, height RMS 465 nm. Scored clock 76.4 s. Notebook estimator on the same frames: 0.044. Tuned on seed 3, not FINAL. Data: `reconstruction/prelim_data/S2-a_seed3_step2.79um` |
| 2026-12-15 | Petar | S2-a | Same estimator. 15 frames, step 1.0 um, same range and settings. Live twin | 3 | 0.153 | 81.9 | In focus 1.00, height RMS 449 nm. Scored clock 112.4 s. Notebook estimator on the same frames: 0.051. Finer step gives no gain and costs 2.5x instrument time. Data: `reconstruction/prelim_data/S2-a_seed3_step1.0um` |
| 2026-12-15 | Petar | S2-a | Same estimator but smoothing the focus curve along depth first (sigma 1 to 4 frames), on the 1.0 um stack. Live twin | 3 | 0.144, 0.135, 0.122, 0.113 (sigma 1, 2, 3, 4) | n/a | Worse than no smoothing (0.153). The in-focus peak is narrow in depth, smoothing blurs it. Bad result, do not use |
| 2026-12-15 | Petar | S2-a | Same estimator but ignoring saturated (>= 253) and black (<= 3) pixels plus a 3 px border in the focus energy. Stacks taken at default contrast 50. Live twin | 1, 2, 3 | 0.088, 0.004, 0.008 (unmasked 0.108, 0.007, 0.152) | n/a | Worse on all three seeds. The edge pixels next to a clipped region carry the focus information. Fix clipping at acquisition instead (contrast 46 cut clipped pixels from 10.6% to 1.2%). Bad result |

Rules:

- Practice seeds are for development. Mark any run on seeds you never tuned on as FINAL.
- Log failed and bad runs too.
- Write the exact command or script name in Notes so someone else can repeat it.

## Silk paper, 60 µm working-distance sweep

EDMORE practice with static geometry caching. See [protocol](SILK.md). Each setting below uses InLens, 20 µm aperture, scan rate 5, a reset of MAG after WD, and one extra validated grab for scoring. Baselines retain Petar's WD grid. Seed 3 was used for selection. Seed 9 is a separate field. The first validation attempt timed out and was rerun. Early pilot runs stopped before scoring to correct API response handling, aperture and performance.

| UTC | Task | Seed | Frames | WD span / step (µm) | Window (px) | Shift (µm) | In focus (%) | RMS (µm) | Time (s) | Score |
|---|---|---|---|---|---|---|---|---|---|---|
| 2026-12-15 21:17 | S2-c | 3 | 5 | 60.0 / 15.0 | 61 | 8 | 93.837 | 12.4572 | 37.96 | 0.0070281 |
| 2026-12-15 21:17 | S2-c | 3 | 7 | 60.0 / 10.0 | 61 | 0 | 94.021 | 12.5306 | 49.39 | 0.00687779 |
| 2026-12-15 21:17 | S2-c | 3 | 7 | 60.0 / 10.0 | 61 | 8 | 94.396 | 12.5734 | 49.96 | 0.00687586 |
| 2026-12-15 21:18 | S2-c | 3 | 13 | 60.0 / 5.0 | 61 | 8 | 95.521 | 12.4356 | 83.95 | 0.00668471 |
| 2026-12-15 21:01 | S2-c | 3 | 9 | 80.0 / 10.0 | 21 | Petar | 93.154 | 12.9249 | 62.69 | 0.00647541 |
| 2026-12-15 21:01 | S2-c | 3 | 5 | 60.0 / 15.0 | 21 | 0 | 93.736 | 13.9193 | 39.07 | 0.00627743 |
| 2026-12-15 21:00 | S2-c | 3 | 7 | 60.0 / 10.0 | 21 | 0 | 90.676 | 14.031 | 49.81 | 0.00592497 |
| 2026-12-15 21:00 | S2-c | 3 | 13 | 60.0 / 5.0 | 21 | 0 | 92.548 | 13.6832 | 86.96 | 0.00586462 |
| 2026-12-15 21:01 | S2-d | 3 | 11 | 60.0 / 6.0 | 121 | 0 | 58.542 | 12.3316 | 73.61 | 0.00419455 |
| 2026-12-15 21:01 | S2-d | 3 | 11 | 60.0 / 6.0 | 121 | 8 | 54.447 | 11.7484 | 71.22 | 0.00410772 |
| 2026-12-15 21:02 | S2-d | 3 | 16 | 60.0 / 4.0 | 121 | 8 | 55.504 | 11.6058 | 100.48 | 0.00406143 |
| 2026-12-15 21:16 | S2-d | 3 | 21 | 60.0 / 3.0 | 121 | 8 | 56.47 | 11.4201 | 132.06 | 0.0040176 |
| 2026-12-15 20:59 | S2-d | 3 | 16 | 60.0 / 4.0 | 21 | 0 | 24.41 | 14.737 | 100.01 | 0.00141016 |
| 2026-12-15 20:58 | S2-d | 3 | 11 | 60.0 / 6.0 | 21 | 0 | 24.067 | 15.1942 | 72.02 | 0.00140495 |
| 2026-12-15 20:58 | S2-d | 3 | 21 | 60.0 / 3.0 | 21 | 0 | 24.887 | 14.6972 | 128.3 | 0.0013856 |
| 2026-12-15 20:59 | S2-d | 3 | 22 | 81.9 / 3.9 | 21 | Petar | 25.057 | 15.2132 | 136.31 | 0.00133337 |
| 2026-12-15 21:18 | S2-c | 9 | 9 | 80.0 / 10.0 | 21 | Petar | 90.499 | 14.2632 | 59.77 | 0.00573004 |
| 2026-12-15 21:19 | S2-c | 9 | 5 | 60.0 / 15.0 | 61 | 8 | 85.032 | 15.3435 | 38.81 | 0.00517151 |
| 2026-12-15 21:18 | S2-c | 9 | 5 | 60.0 / 15.0 | 21 | 0 | 84.976 | 15.6619 | 38.19 | 0.00506861 |
| 2026-12-15 21:19 | S2-d | 9 | 11 | 60.0 / 6.0 | 121 | 0 | 66.548 | 11.6226 | 74.33 | 0.00505121 |
| 2026-12-15 21:19 | S2-d | 9 | 22 | 81.9 / 3.9 | 21 | Petar | 31.918 | 13.5202 | 134.41 | 0.00191451 |

## Matched SE2 runs (2026-12-15, Liza)

[Protocol and exact commands](SILK.md#paired-se2-acquisition). All settings matched to prior InLens stacks. Each row uses a complete SE2 series. Only single-detector scores use the official scorer. The last three columns report offline RMS in µm.

|Task|Seed|Frames|SE2 focus %|SE2 RMS µm|Time s|SE2 score|Dual series|SE2 + InLens mask|SE2 + own mask|
|---|---|---|---|---|---|---|---|---|---|
|S2-c|3|5|94.083|11.744|47.172|0.007365|11.946|9.137|9.668|
|S2-c|9|5|88.57|15.028|46.05|0.005437|14.815|11.819|12.332|
|S2-d|3|11|75.502|8.508|82.823|0.007707|8.975|6.631|6.363|
|S2-d|9|11|77.705|11.601|72.509|0.005925|11.875|7.833|8.115|

## S2 multi-detector test, 2026-12-15, Liza

Practice seed 17, same centre at two magnifications. The SE2 grids and InLens threshold (89 after Gaussian sigma 2 px, last WD) were fixed from prior work. For each task use InLens at the largest stack WD and aBSD A–D at the median WD of the SE2 per-pixel selection. Zero tilt. Use the same 20 µm aperture, scan rate 5, and 2048 × 1536 store as the single-detector runs.

| Task | Detectors | Frames | RMS µm | Focus % | Cumulative s | Practice score |
|---|---|---:|---:|---:|---:|---:|
| S2-c | SE2 | 5 | 13.006 | 91.07 | 32.34 | 0.006593 |
| S2-c | SE2 + InLens | 6 | 9.932 | 95.81 | 39.59 | 0.008959 |
| S2-c | SE2 + InLens + aBSD | 10 | 9.681 | 96.14 | 65.11 | 0.008867 |
| S2-d | SE2 | 11 | 11.529 | 56.61 | 67.13 | 0.004378 |
| S2-d | SE2 + InLens | 12 | 9.692 | 55.16 | 74.32 | 0.005013 |
| S2-d | SE2 + InLens + aBSD | 16 | 8.290 | 45.96 | 101.18 | 0.004687 |

The three score_s2 checkpoints are cumulative in the same session, including diagnostic overhead. No score or reference was passed into the estimator. Each output pixel and WD are from the same recorded SE2 frame. The private simulator reuses the static rendering and ideal yields for identical views, with detector response, noise and blur applied to each exposure.

Subtract each quadrant's 0.5th percentile and scale by its 75th percentile above this floor. This approximate normalization may confound signal and calibration. Rotate the difference signals into image coordinates and solve a weighted screened Poisson system at quarter resolution. A 2 µm regularization length, low visibility and edge gates limit smoothing across boundaries. Gradient correlations in the report are diagnostic only, on regions with confidence over 0.25, relief below 4 µm in an 11 px window, height over 3 µm and reference slope below 2. Height panels align the global offset to the reference for display.

Offline variant keeps the SE2 + InLens image and recorded WD with the full height estimate. At the same full run time, estimated scores are 0.008837 (c) and 0.005626 (d). These are formula estimates, not fresh runs. The evaluation script saves both the selected outputs and estimates in the sibling silk-BSD folder.

Reproduce in a clean output folder (the acquisition script refuses to overwrite an existing run). Execute each command only after the preceding command succeeds.

```powershell
$py = "../MLM3_Challenges/.venv/Scripts/python.exe"
& $py silk_multidetector.py 17 S2-c S2-d
& $py bsd_report.py 17
& $py bsd_package.py 17
& $py bsd_separate.py 17
```

## Silk-paper endpoint study, 2026-12-15, Liza

Practice, two seeds. Each task acquires SE2 first (S2-c 5 planes at 15 µm, S2-d 11 at 6 µm), then InLens and four separate aBSD segments at each endpoint. Drift and stage errors are off. The same settings and static-view cache as the previous study were used. The reference geometry for seed 17 matches the earlier run. Noise differs for S2-d. The three checkpoints within each field share the exact SE2 stack. All cumulative scores below use score_s2.

| Task | Seed | Method | Frames | In focus % | RMS µm | Seconds | Score |
|---|---|---|---|---|---|---|---|
| S2-c | 17 | SE2 | 5 | 91.067 | 13.006 | 32.298 | 0.006594 |
| S2-c | 17 | SE2 + 2 InLens | 7 | 95.505 | 10.151 | 45.156 | 0.008665 |
| S2-c | 17 | SE2 + 2 InLens + 8 aBSD | 15 | 95.505 | 9.911 | 93.208 | 0.008257 |
| S2-d | 17 | SE2 | 11 | 56.688 | 11.532 | 66.797 | 0.004385 |
| S2-d | 17 | SE2 + 2 InLens | 13 | 55.118 | 10.399 | 79.345 | 0.004637 |
| S2-d | 17 | SE2 + 2 InLens + 8 aBSD | 21 | 55.118 | 9.076 | 126.823 | 0.004959 |
| S2-c | 23 | SE2 | 5 | 94.963 | 11.873 | 33.222 | 0.007515 |
| S2-c | 23 | SE2 + 2 InLens | 7 | 96.385 | 10.327 | 50.291 | 0.008529 |
| S2-c | 23 | SE2 + 2 InLens + 8 aBSD | 15 | 96.385 | 10.007 | 99.839 | 0.008176 |
| S2-d | 23 | SE2 | 11 | 65.748 | 9.172 | 67.334 | 0.006375 |
| S2-d | 23 | SE2 + 2 InLens | 13 | 63.243 | 8.574 | 80.207 | 0.006432 |
| S2-d | 23 | SE2 + 2 InLens + 8 aBSD | 21 | 63.243 | 7.262 | 128.319 | 0.007077 |

AIF and WD use SE2 pixels with a substrate mask from the mean InLens image after smoothing (sigma 2 px, threshold 89). They were bit-identical before and after adding aBSD. For height, mix each corresponding quadrant using the same near weight a²/(a²+(1−a)²), a = clipped initial height / 60 µm. Use the prior screened gradient integration. The control runs used only one quadrant set with the same two-InLens guide. With that mask, one set at minimum WD had RMS within 0.04 µm of two sets on all four fields.

An exploratory offline variant used only the largest-WD InLens frame to identify substrate and both InLens frames for the edge guide, with weights from the initial SE2 height. RMS for seeds 17 and 23 respectively was 9.70 and 9.90 µm on S2-c, 8.21 and 6.56 µm on S2-d. No timed score for this variant. These two samples do not establish generalization.

Run in order in the team checkout with the challenge interpreter. Stop on any nonzero exit and review the reported input or acquisition error. Use a fresh sibling silk-endpoints directory. Existing acquisitions are protected from overwrite.

    python endpoints.py 17 23
    python endpoint_check.py 17 23
    python endpoint_alternative.py
    python endpoint_report.py 17 23

## Paired silk benchmark, 15–16 December 2026, Liza

EDMORE practice, two previously explored seeds, two magnifications per seed. Run paired_bench.py followed by paired_report.py. Team baseline cab62f0 with PETAR_STACK, window 21 and validated scale. Current uses the two endpoints and the max-WD InLens substrate mask. Both use the static view cache and one final control exposure. Scores include that exposure. The interrupted S2-d 17 Current session was restarted. Reference maps match exactly.

|Task|Seed|Method|Frames incl. control|RMS µm|Focus %|Time s|Score|
|---|---|---|---|---|---|---|---|
|S2-c|17|Petar|10|13.626|89.152|60.244|0.0059027|
|S2-c|17|Current|16|9.69|95.805|93.744|0.0084637|
|S2-c|23|Petar|10|12.08|94.231|59.995|0.0070335|
|S2-c|23|Current|16|9.896|96.474|93.8|0.0083464|
|S2-d|17|Petar|23|17.315|31.599|139.239|0.0014727|
|S2-d|17|Current|22|8.437|56.744|128.212|0.0054765|
|S2-d|23|Petar|23|9.894|28.569|135.099|0.0023332|
|S2-d|23|Current|22|6.562|66.198|128.219|0.0081873|

## 2026-12-16 | Adaptive dual-detector S2 practice

Use the MLM3 environment from the repository root. Run `python adaptive.py 17`
and `python adaptive.py 23`, then `python adaptive_report.py 17` and
`python adaptive_report.py 23`. The paired comparison needs the earlier
silk-paired/paired.csv and runs with `python adaptive_compare.py`.
A private twin reuses static geometry. Each exposure has its own detector
response and noise. Keep outputs outside git in ../adaptive-results.
Completed runs are reused. Archive them before repeating a run.

Nine InLens scouts cover the nominal challenge relief plus margins. Local
focus peaks estimate the lower and upper textured surfaces. Quantiles
suppress outliers but can miss isolated tips. Sparse evidence retains the
whole search envelope. Paired InLens and SE2 focal planes use the nominal
20 µm aperture DOF to choose spacing. Signed height increases toward the
column. Height zero is the largest main-stack WD. Dark pores in the paper
use SE2 sharpness inside the InLens mask, falling back to the lowest plane.
AIF picks actual InLens pixels for tin and SE2 pixels for silk. The height
refinement combines ABCD quadrants at two WDs using a shared per-pixel
blend and screened slope integration. No practice truth enters reconstruction.
The report verifies pixel and WD provenance and removes one global height
offset for validation. Error plots clip at the 97th percentile of absolute
error. RMS includes all pixels.

Matched paper results averaged over practice seeds 17 and 23

| Task | Frames old / new | Focus % old / new | RMS µm old / dual / dual + BSD | Score old / new |
|---|---|---|---|---|
| S2-c | 16 / 22 | 96.14 / 97.25 | 9.793 / 9.551 / 8.615 | .008405 / .009240 |
| S2-d | 22 / 42 | 61.47 / 77.27 | 7.500 / 6.814 / 6.108 | .006832 / .008959 |

Old means the previous SE2 stack with InLens and BSD endpoints, including
a final control frame. New scores the last co-located BSD frame. Two
practice seeds informed development. Generalization to hidden seeds is open.

Tin uses the weaker structure-tensor eigenvalue to reduce false line focus
peaks. A separate 12-frame coordinate search tunes the X and Y stigmators
in 4 and 1.5 unit steps after scouting. Reacquire all planes if settings
change. Built-in automatic stigmation timed out at 240 s in a separate trial.

| Task | Frames | Pairs | Step µm | Focus % before / tuned | Tuned RMS µm dual / dual + BSD |
|---|---|---|---|---|---|
| S2-a | 47 | 9 | 2.625 | 77.13 / 98.70 | .711 / .289 |
| S2-b | 59 | 15 | 1.1875 | 5.06 / 95.46 | .833 / .417 |

Run adaptive_export.py after both reports to write the TIFF archive. The
report uses tuned/ for tin and final/ for paper. The earlier untuned tin
series in final/ can be inspected locally with the --baseline report flag.
