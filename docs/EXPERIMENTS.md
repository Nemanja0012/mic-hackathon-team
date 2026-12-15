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

Rules:

- Practice seeds are for development. Mark any run on seeds you never tuned on as FINAL.
- Log failed and bad runs too.
- Write the exact command or script name in Notes so someone else can repeat it.
