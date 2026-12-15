# Experiment log

One row per run. Everyone adds rows. This is the raw material for the paper, so be honest and exact.

| Date and time (UTC) | Who | Task | Method and settings | Seeds | Score | Instrument time (s) | Notes |
|---|---|---|---|---|---|---|---|
| 2026-12-15 | Bojana | S2-a | Baseline: focus stack, step = 1.0 x DOF, 5 frames, sharpest frame per pixel (fallback fusion in run_s2.py). Harness | 3 | 0.0501 | 33 | In focus 0.948, height RMS 1693 nm. Command: `python -m acquisition.run_s2 S2-a 3 harness` |
| 2026-12-15 | Bojana | S2-b | Same, 8 frames. Harness | 3 | 0.0024 | 50 | In focus 0.096, height RMS 3640 nm. Step of 2 um is too coarse for this field |
| 2026-12-15 | Bojana | S2-c | Same, 4 frames. Harness | 3 | 0.0028 | 28 | In focus 0.733, height RMS 24577 nm. Height error dominates |
| 2026-12-15 | Bojana | S2-d | Same, 13 frames. Harness | 3 | 0.0016 | 77 | In focus 0.420, height RMS 22550 nm. Height error dominates |
| 2026-12-15 | Claude (bench v0, for Boris) | S2-a | Bench: `s2_stack_baseline`, same code as the row above, through the instrument proxy. Harness | 3 | 0.0501 | 33.4 | Equals `python -m acquisition.run_s2 S2-a 3 harness` (0.050088 both ways). Command: `python -m bench.run --solver s2_stack_baseline --tasks S2-a --seeds smoke` |
| 2026-12-15 | Claude (bench v0, for Boris) | S3-d | Bench: `s3_topview_baseline`, 0 deg top view, 7 coarse + 9 fine frames (1024 x 768), 60 um aperture, parabola on sharpness, `heightmap_mesh`. Harness | 3 | 0.1231 | 19.2 | F 0.124, P 0.096, R 0.175, tau 20 nm; wall 141 s. First S3 number, not tuned. Command: `python -m bench.run --solver s3_topview_baseline --tasks S3-d --seeds smoke` |
| 2026-12-15 | ML / reconstruction (name to add) | S2-a | Own estimator: band-pass (DoG sigma 1, window 15) focus energy, Gaussian peak fit, edge-aware smoothing of the height map (lam 20, sigma_i 50). 6 frames, step 2.79 um (0.5 x DOF), detector brightness 46, contrast 46. Live twin | 3 | 0.157 | 32.8 | In focus 1.00, height RMS 465 nm. Scored clock 76.4 s. Notebook estimator on the same frames: 0.044. Tuned on seed 3, not FINAL. Data: `reconstruction/prelim_data/S2-a_seed3_step2.79um` |
| 2026-12-15 | ML / reconstruction (name to add) | S2-a | Same estimator. 15 frames, step 1.0 um, same range and settings. Live twin | 3 | 0.153 | 81.9 | In focus 1.00, height RMS 449 nm. Scored clock 112.4 s. Notebook estimator on the same frames: 0.051. Finer step gives no gain and costs 2.5x instrument time. Data: `reconstruction/prelim_data/S2-a_seed3_step1.0um` |
| 2026-12-15 | ML / reconstruction (name to add) | S2-a | Same estimator but smoothing the focus curve along depth first (sigma 1 to 4 frames), on the 1.0 um stack. Live twin | 3 | 0.144, 0.135, 0.122, 0.113 (sigma 1, 2, 3, 4) | n/a | Worse than no smoothing (0.153). The in-focus peak is narrow in depth, smoothing blurs it. Bad result, do not use |
| 2026-12-15 | ML / reconstruction (name to add) | S2-a | Same estimator but ignoring saturated (>= 253) and black (<= 3) pixels plus a 3 px border in the focus energy. Stacks taken at default contrast 50. Live twin | 1, 2, 3 | 0.088, 0.004, 0.008 (unmasked 0.108, 0.007, 0.152) | n/a | Worse on all three seeds. The edge pixels next to a clipped region carry the focus information. Fix clipping at acquisition instead (contrast 46 cut clipped pixels from 10.6% to 1.2%). Bad result |

Rules:

- Practice seeds are for development. Mark any run on seeds you never tuned on as FINAL.
- Log failed and bad runs too.
- Write the exact command or script name in Notes so someone else can repeat it.
