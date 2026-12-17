# S2-c / S2-d silk paper: frozen V1 solution (Petar)

`solution.py` exposes `solve_s2(session) -> dict(image, focus_wd_mm, height_um)` for tasks S2-c and S2-d.
Trained offline on practice seeds (< 1000) only; nothing is trained at evaluation time; no truth / last_truth / TwinSet / TwinRandomize / session.sem.

**Pipeline:** P2 acquisition (16 frames: aperture 20 um InLens/SE2/aBSD A-D reference + aperture 120 um InLens/SE2 at 5 heights) ->
classical dual-aperture depth + raw focus-stack + fine-scale features -> HGB (400 it) + high-frequency residual HGB -> relative height map ->
absolute WD from the acquired frames (minus a fixed training-derived bias) -> aperture-20 InLens focus stack at K unique WDs spanning the
predicted height range (pitch 30 um S2-c, 4 um S2-d); every pixel is taken from the acquired frame nearest to its predicted height and reports that frame's WD.
Ends at aperture 20 um; the last grabbed frame is the task field.

## Official evaluator results (unmodified `sem_3d_surface/evaluate.py --fresh-twin`, seed 311, 1024 x 768 store)
| Task | Twin | Score | RMS | in-focus F | instrument time |
|---|---|---|---|---|---|
| S2-c | EDMORE without PR #13 | 0.0355 | 2.38 um | 0.997 | 79.7 s |
| S2-d | EDMORE without PR #13 | 0.0290 | see results json | see json | 103 s |
| S2-c | EDMORE with PR #13 (truth follows image shift) | 0.0324 | 2.62 um | 0.996 | 78.7 s |

(S2-d with PR #13 and the 2048 variants were still running when this branch was pushed.)

## Caveats
- All results are at the **1024 x 768** store; the README specifies 2048 x 1536 frames. The scorer accepts either, but compliance is not confirmed (to be clarified with the organisers).
  `S2_FINAL_STORE=2048` selects an experimental hybrid (P2 at 1024, focus stack at 2048, maps upsampled); it is not validated.
- Development data/labels came from twins without EDMORE PR #13; with PR #13 the S2-c score is ~9% lower.

## Install / hardware
Python 3.14, `pip install -r requirements.txt`; CPU only (16 cores, ~14 GB RAM used); ~50-60 s processing per specimen, 80 s (S2-c) / ~105 s (S2-d) instrument time.
Run: `python sem_3d_surface/evaluate.py --solution petar-silk-final/solution.py --task S2-c --seeds 311 --fresh-twin`.
