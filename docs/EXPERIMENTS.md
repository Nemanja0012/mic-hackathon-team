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

| 2026-12-15 | Bojana | S2-a | Detector sweep on untuned seeds 11, 12, 13 (mean of 3 scores): InLens / SE2 / both. Harness | 11, 12, 13 | 0.1446 / 0.1707 / 0.1661 | 44 / 44 / 84 | Per seed (InLens, SE2, both): s11 0.159, 0.154, 0.153; s12 0.127, 0.154, 0.144; s13 0.158, 0.205, 0.202. `python -m acquisition.run_s2 S2-a <seed> harness <detector>` |
| 2026-12-15 | Bojana | S2-b | Same sweep (mean of 3 scores) | 11, 12, 13 | 0.1381 / 0.1545 / 0.1629 | 72 to 77 / 72 to 99 / 139 to 150 | s11 0.094, 0.136, 0.122; s12 0.235, 0.242, 0.257; s13 0.086, 0.086, 0.110. Both is best on average, but by only 5% over SE2, for twice the time |
| 2026-12-15 | Bojana | S2-c | Same sweep (mean of 3 scores) | 11, 12, 13 | 0.00442 / 0.00472 / 0.00462 | 28 / 28 / 51 | Height RMS 14.6 to 19.3 um on all three. Detector matters little here |
| 2026-12-15 | Bojana | S2-d | Same sweep (mean of 3 scores) | 11, 12, 13 | 0.00408 / 0.00523 / 0.00457 | 88 to 99 / 94 to 99 / 171 to 193 | SE2 best on every seed (s11 0.0056, s12 0.0075, s13 0.0027) |
| 2026-12-15 | Bojana | S2-a to S2-d | Detector sweep summary, 36 runs | 11, 12, 13 | see notes | n/a | SE2 alone has the best or near-best mean on every task (a 0.171, b 0.155, c 0.0047, d 0.0052) and is never worse than InLens on average. Both only wins S2-b and costs about twice the time. The seed-3 finding that InLens beats SE2 on S2-b and S2-d did not hold. Default to SE2. Seeds 11 to 13 were not used for tuning, but the settings were tuned on seed 3, and these are practice seeds, so not FINAL |

Rules:

- Practice seeds are for development. Mark any run on seeds you never tuned on as FINAL.
- Log failed and bad runs too.
- Write the exact command or script name in Notes so someone else can repeat it.
