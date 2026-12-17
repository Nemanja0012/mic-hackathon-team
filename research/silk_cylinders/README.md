# Silk paper (S2-c, S2-d): fibre-region depth from focus

Overnight work, 16 to 17 Dec 2026, on Nemanja's PC with Claude (Opus 5.5). Classical image processing only: no
learning, no weights. Status: research code on branch `nemanja/silk-cylinders`, **not yet wired into the team's
`solution.py`**. Everything below was run on the EDMORE SEM twin (option A, the backend the organisers score on).

## Result in one table

Official `score_s2` (mlm3.sem.score) on the twin, val seeds 800 to 802, task S2-c:

| Solver | Seed 800 | Seed 801 | Seed 802 | Mean | In focus | Height RMS | Instrument time |
|---|---|---|---|---|---|---|---|
| Organisers' template (`MLM3_Challenges/sem_3d_surface/solution.py`) | 0.0033 | 0.0043 | 0.0039 | **0.0039** | 0.78 to 0.84 | 17.3 to 20.9 um | 71 to 72 s |
| Our hand-in (`solution.py`, s2_bottom_up paper path) | 0.0055 | 0.0071 | 0.0055 | **0.0061** | 0.81 to 0.92 | 11.5 to 13.6 um | 60 s |
| **This work (`solution_silk.py`)** | 0.0123 | 0.0137 | 0.0143 | **0.0134** | 0.97 to 0.98 | 6.6 to 7.6 um | 12 to 13 s |

S2-c: 2.2 x our hand-in, 3.5 x the organisers' template, better on every seed.

Task S2-d, same seeds:

| Solver | Seed 800 | Seed 801 | Seed 802 | Mean | In focus | Height RMS | Instrument time |
|---|---|---|---|---|---|---|---|
| Organisers' template | 0.0008 | 0.0008 | 0.0008 | **0.0008** | 0.23 to 0.25 | 24.7 to 25.9 um | 72 to 73 s |
| Our hand-in (`solution.py`) | 0.0016 | 0.0027 | 0.0023 | **0.0022** | 0.30 to 0.42 | 12.8 to 15.4 um | 133 to 135 s |
| **This work (`solution_silk.py`)** | 0.0019 | 0.0049 | 0.0118 | **0.0062** | 0.41 to 0.59 | 4.8 to 20.9 um | 16 to 17 s |

S2-d: 2.8 x our hand-in and 7.4 x the organisers' template, better on every seed, but unstable (seed 800 RMS 20.9
um). Cause, found on train seeds: under-segmentation. At S2-d a few rim-bounded regions cover 25 to 40 % of the field
and span several fibres (height spread 10 to 17 um inside one region), and each region gets one height.

For comparison, from Slack (Petar, 16 to 17 Dec, not re-run here, other seeds 9/10, learned U-Net correction on
InLens + aBSD + focus map): S2-c 0.0202 / 0.0212, S2-d 0.0094 to 0.0120.

## The idea

Nemanja's idea: find the fibres by their edges and use them as the surface. It fits the twin's paper model exactly
(EDMORE `sem_twin/paper.py`, public): the surface is the top of a union of cylinders (silk filaments, radius 4 to 6
um) over flat tape, and every height jump lies on a bright fibre rim.

1. **Regions from rims.** A white top-hat on a clean 20 um aperture image finds the bright rims (85th percentile
   threshold, opening, closing). The rims cut the field into about 200 patches (S2-c) or about 25 (S2-d); each
   patch is one piece of one fibre, or of the tape.
2. **One height per patch from focus.** A 120 um aperture focus stack (allowed: 20 um or larger; the large aperture
   makes the depth of field short) at the fastest scan. For each frame the band-pass energy (difference of
   Gaussians, squared) is summed over every pixel of a patch, and the peak over the frames, with a sub-frame
   parabola on the log, gives the patch height. Thousands of pixels vote, so the shot noise of single pixels
   averages out.
3. **Rim pixels go to the upper fibre.** The bright band is the steep flank of the higher fibre, so each rim pixel
   takes the highest patch within 6 px (grey dilation of the patch ranks).
4. **Image and WD per pixel.** 20 um aperture frames at fixed heights (S2-c: 3 frames at 2, 30, 58 um above the
   start WD, scan rate 2; S2-d: 14 frames every 6 um, scan rate 0). Each pixel comes from the frame nearest to its
   estimated height. The last frame grabbed is a 20 um task frame.

Acquisition per episode: S2-c 16 + 3 frames, S2-d 16 + 14 frames. Computation about 2.4 s (OpenCV filters).

## Why paper is hard (what the numbers say)

- The score wants 100 nm precision on 70 um of relief: 1 / (1 + RMS / 100 nm). Even 2 um RMS gives 0.048.
- The surface is cliffs. With the true height per patch, 4 % of pixels (on rims) carry 84 % of the squared error;
  inside patches a plane is within 1.3 to 1.5 um. Rim assignment is the problem, not focus measurement.
- At S2-c (98 nm pixel) even the 120 um aperture blurs only 1 to 2 px at 10 um defocus, less than the shot noise at
  fast scan: per-pixel depth from focus is nearly blind. That is why per-pixel methods stayed at 13 to 16 um.
- The pores (tape) have almost no texture: stereo cannot match there.
- S2-d: the depth of field at 50 nm is about +-3.7 um, so the in-focus fraction depends on the height estimate.

## Everything tried

Offline numbers are height RMS against truth on train seeds; the formula's height factor is 1 / (1 + RMS / 0.1 um).

| What | Where | Result | Verdict |
|---|---|---|---|
| Per-pixel depth from focus, 120 um stack, windows 7 to 31 px | S2-c seed 5 | 15.6 to 28 um | bad: blur below noise |
| Per-pixel depth from focus, 20 um stack | S2-c seed 5 | 28.5 to 33 um | worse |
| Tilt stereo (stage 5 and 10 deg, rectified, OpenCV SGBM) | S2-c, S2-d seed 5 | 13 to 15 um | bad: median error 2 um, but pores and fibres along the disparity direction fail |
| Stereo + robust plane per region | S2-c seed 5 | 13 to 16 um | bad: whole pore regions wrong |
| Region depth from focus, flat patches, rim to nearest patch | S2-c seeds 5, 17 | 7.2 to 7.8 um | good |
| ... rim to highest patch within 6 px | S2-c 5 seeds | 7.08 um mean (6.1 to 9.1) | **used** |
| Cylinder profile near the rims (oracle) | S2-c | no gain | rejected |
| Band rule (pixel between two patches goes to the upper one) (oracle) | S2-c | 6.7 to 6.2 um, small | not used yet |
| Segmentation from 2 frames instead of 26 | S2-c | same or better | used |
| Stack step 2 / 4 / 6 um | S2-c | 7.2 / 7.2 / 7.1 um | 6 um used |
| S2-d, band-pass 2 / 5 px, stack step 6 um | S2-d seeds 5, 17, 42 | 5.5 to 5.7 um (seed 17) | used |
| Image frame per pixel by sharpness (classic focus stacking) | S2-d | 17 to 33 % within the DOF | bad on the twin; by estimated height 47 to 82 % |

## Findings worth knowing

- **Negative tilt stops at -4 deg** (spec: -4 to 70). A request for -5 or -10 stays at the last position.
- **Tilt geometry is exactly affine** (residual 0.02 px): a point at height z moves -z sin T / pixel along the
  image direction of stage +y, and image distances along it shrink by cos T. Useful for S3.
- **On the twin the clock is wall time** except that each Grab counts at its frame time: our computation and every
  other API call count. `last_truth` per frame cost about 600 s of clock in a collection run.
- **Depth of field from the column** (TwinColumn, 20 um aperture, 15 kV, d50 at 30 um defocus): 270 nm at WD 5.8 mm
  and condenser 13.4, 63 nm at WD 30 mm and condenser 14. A long working distance and a low probe current
  (`AP_IPROBE`, the condenser follows) lengthen the depth of field at the same aperture. **Open decision for
  Nemanja:** the low probe current is a normal setting; the long working distance is classic SEM practice for
  depth of field and keeps the 20 um aperture, but decide whether it is in the spirit of the rules before using it.
- **S2-d hidden astigmatism:** the probe is smallest about 2 um from the nominal focus (27 nm at 0, 8 nm at 2 um),
  which eats into the +-3.7 um window. `CMD_AUTO_STIG` (SmartSEM auto function) is being tested.
- **Scorer loophole, not used:** `score_s2` takes `nanmean` of the height error, so NaN heights are skipped. We do
  not use it; worth telling the organisers.

## Tried after the first push (17 Dec, morning)

| What | Where | Result | Verdict |
|---|---|---|---|
| S2-d lower probe current 1 nA (`AP_IPROBE`) for the image frames | twin, train seed 17 | 0.0017 (base 0.0114), RMS 27 um | bad: darker, noisier frames break the segmentation |
| Same + `CMD_AUTO_STIG` | twin, train seed 17 | 0.0017, +25 s | bad |
| Same + image frames every 9 um | twin, train seed 17 | 0.0011 | bad |
| One shared tape height from focus (dark regions by Otsu) | S2-c 5 train seeds | 7.08 -> 7.28 um | worse: tape focus is biased +8 to +15 um (textureless, picks up fibre blur) |
| Tape height = lowest fibres minus a gap (leave-one-out) | S2-c 5 train seeds | 7.08 -> 7.23 um | no gain |
| Split regions by a grid (96 to 512 px tiles) | S2-c, S2-d train | S2-d 8.82 -> 7.59 um at 256 px (one seed better, one worse); S2-c worse at every size | not used: small pieces have weak focus |

## Next

- S2-d: split only regions whose focus curve is broad or has two peaks; better rims at S2-d.
- S2-c: place the cliff on the rim band edge (84 % of the error is on rims).
- Route S2-c and S2-d in the team's `solution.py` to this solver, or compare with Petar's net on the same seeds
  (needs Nemanja's decision).

## Files

| File | What |
|---|---|
| `solution_silk.py` | `solve_s2(session, params=None)` for S2-c and S2-d, SmartSEM calls only |
| `silk_regions.py` | the reconstruction (regions, focus per region, rim rule) |
| `segment.py` | rims, regions, robust plane fits, rim rules |
| `stereo.py` | tilt-stereo rectification (kept for S3; not used for S2) |
| `eval_twin.py`, `run_eval.sh`, `jobs_c.txt` | scores a solution on a chosen twin port as the organisers' `evaluate.py` does; results in `eval/results.jsonl` |
| `collect.py`, `collect_tilt.py` | dense training data on the twin (train seeds only), saved outside git |
| `offline.py`, `t_*.py` | offline experiments on the saved data, one script per row of the table above |
| `sol_*.py` | parameter variants for the S2-d A/B |

## How to run

```sh
export EDMORE=/path/to/EDMORE
python -m sem_twin --api-port 8300 --no-browser          # in EDMORE/vendor/sem-twin; more twins on 8301, 8302
python research/silk_cylinders/eval_twin.py $PWD/research/silk_cylinders/solution_silk.py S2-c 800 8300 silk
```

The dense data (about 3 GB, S2-c seeds 5, 17, 42, 101, 250; S2-d seeds 5, 17, 42; tilt series S2-c and S2-d seed
5) is on Nemanja's PC in `Hakaton/data/`, not in git. `collect.py` regenerates it (about 30 to 50 min per episode
with 3 twins).

Seeds: train 0 to 799 for development, val 800 to 849 for comparison (ADR 0005). Test seeds 850 to 899 not run yet.
