# Handoff: silk paper (S2-c, S2-d), 17 Dec 2026

For a new session on Nemanja's laptop. Branch `nemanja/silk-cylinders`. Read `README.md` in this folder for the method
and the full list of experiments; this file is the short state.

## Status in one line

Classical fibre-region solver for silk, `research/silk_cylinders/solution_silk.py`. It beats both our hand-in and the
organisers' template on every val seed. It is **not** wired into the team's `solution.py`; that is Nemanja's decision.

## Official scores (score_s2 on the EDMORE twin, val seeds 800, 801, 802)

| Solver | S2-c mean | S2-d mean | Time per run |
|---|---|---|---|
| Organisers' template | 0.0039 | 0.0008 | 72 s |
| Our hand-in `solution.py` (s2_bottom_up) | 0.0061 | 0.0022 | 60 s (S2-c), 133 s (S2-d) |
| **solution_silk.py** | **0.0134** (0.0123 / 0.0137 / 0.0143) | **0.0062** (0.0019 / 0.0049 / 0.0118) | 12 to 17 s |

Test seeds 850 to 899 are not run yet. Per-run JSON is in `eval/results.jsonl` (the eval arrays are git-ignored).

## Organisers' rules (what the final evaluation does)

- They run our `solution.py` themselves on **secret seeds (1000 and above), 3 seeds per task**, inside a session they
  open on the SEM twin (option A, EDMORE). Source: Christoph Koch's reply, forwarded by Boris on Slack, 16 Dec.
- Hand-in: a git repo (or zip) with `solution.py` holding `solve_s2(session) -> {"image", "focus_wd_mm", "height_um"}`
  and `solve_s3(session, out_path)` (PLY, OBJ or STL in um, region frame). Implement only the tasks we enter.
- Use only the session and the SmartSEM calls. Whether twin-only calls (TwinProbe, probe current, condenser,
  retries) are allowed at final scoring is still an **open question**. Petar asked the organisers; no answer seen yet.
- `score_s2` = full_res (aperture at least 19.5 um at the last grab) x in-focus fraction (probe d50 at each pixel's
  defocus within the target) x 1 / (1 + height RMS / 100 nm) x 1 / (1 + t / 600 s). The truth is the last grabbed
  frame; the mean height offset is removed.
- Clock on the twin = wall time since session start, each Grab counted at its frame time. Our computation counts.
  `evaluate.py` has a 1.5 h wall limit per seed.
- Team rules: develop on train seeds 0 to 799, compare on val 800 to 849, final numbers on test 850 to 899, keep 900
  to 999 untouched (ADR 0005). Log every experiment in `docs/EXPERIMENTS.md`. Never push to main; Nemanja merges.

## Problems (honest)

1. **Silk can only score low.** Height factor at 7 um RMS is about 0.014; even 1 um would be 0.09. Silk is two of the
   four S2 tasks, but doubling our silk score adds only about +0.003 to the mean. The S2-b collapses (below) are
   worth about 15 times more.
2. **S2-c: the error sits on the fibre edges.** Each fibre piece's height is good (about 1.5 um inside), but rim
   pixels (4 % of the image) carry 84 % of the error. The open work: put the cliff on the right side of each bright
   rim, to the pixel.
3. **S2-d is unstable** (RMS 4.8 to 20.9 um). The rims do not always split fibres, so one region can cover several
   fibres at different heights and gets one height. Grid splitting, gated or not, did not fix it reliably.
4. **Pores (tape) cannot be measured by focus**: biased 8 to 15 um high. A shared tape height did not help.
5. **Scorer loophole, not used**: `score_s2` uses nanmean, so NaN heights are skipped. Worth telling the organisers.
6. **Open decision for Nemanja**: a long working distance gives more depth of field at the same 20 um aperture. It is
   untested. Decide whether it is in the spirit of the rules before anyone uses it.

## What failed (logged in README and EXPERIMENTS)

Per-pixel focus, tilt stereo, stereo plus planes, cylinder fits, lower probe current, auto-stigmation, wider frame
spacing, shared tape height, tape from geometry, grid splitting of regions.

## Latest from Slack #biosense-team (17 Dec morning)

- **Petar** (06:17): tin balls on the twin: S2-a 0.578 mean (seeds 9 to 12), S2-b 0.37 mean (seeds 6 and 7
  collapsed, height RMS 331 and 407 nm). Silk with a learned U-Net correction (ML): S2-c 0.020 / 0.021, S2-d about
  0.010 on seeds 9 and 10; Nemanja says the final net is not built yet. Night data: S2-c and S2-d seeds 21 to 80
  captured. Branches pushed: `petar/s2-ball-model`, `petar/s3-roma-pack`; `petar/s2-silk-net` is local only.
  To do: look at the S2-b collapses.
- **Teodora** (16 Dec): S3 unified pipeline, twin scores 0.47 to 0.58; about 800 s of the 1100 s is RoMa matching
  on the CPU, which costs time factor.
- **Boris**: suggested DeepLSD (arxiv 2212.07766), a trainable line-segment detector (ML, made for straight lines;
  silk fibres are curved). His PR #60 (multidetector solver for S2-c and S2-d) is merged in main; Petar quotes it
  at 0.0084 on S2-c; not scored on the twin here.

## How to run (needs EDMORE and a twin)

```sh
export EDMORE=/path/to/EDMORE
python -m sem_twin --api-port 8300 --no-browser   # in EDMORE/vendor/sem-twin
python research/silk_cylinders/eval_twin.py $PWD/research/silk_cylinders/solution_silk.py S2-c 800 8300 silk
```

The dense training data (about 3 GB) is on the desktop PC only, in `Hakaton/data/`, not in git.

## Suggested next step

Either S2-b collapses (bigger gain for the team) or S2-c edge placement (silk). Nemanja to choose.
