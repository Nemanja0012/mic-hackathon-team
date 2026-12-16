# Silk paper on the GeminiSEM twin

Practice experiment using team commit cab62f0, MLM3_Challenges 7043f1d and EDMORE 82263a1. Use the three repositories as siblings. Run from the root of the team checkout in PowerShell with the challenge environment.

## Latest algorithm and paired benchmark

For a fresh checkout, use the sibling repositories and versions listed above. Install the challenge and twin requirements, NumPy, SciPy, OpenCV, Pillow and Matplotlib in one Python environment. From the team repository root, run these commands in order. Stop on error.

```powershell
python endpoints.py 17 23
python endpoint_check.py 17 23
python endpoint_alternative.py
python endpoint_report.py 17 23
python paired_bench.py
python paired_report.py
```

The first four commands produce silk-endpoints, including the reference maps required by the benchmark audit. Use a fresh output directory. The last two commands compare the team InLens baseline and the latest variant on the same practice fields and write silk-paired/paired.csv and paired.png. The local twin uses loopback ports 8475 and 8482. No physical microscope is required.

The current implementation is the Current path in paired_bench.py. It uses a primary SE2 stack, two InLens frames and two sets of four aBSD quadrants. The largest-WD InLens frame identifies substrate. Both endpoints guide height integration in silk_slopes.py. The delivered image and focus WD come from SE2. BSD affects height only. The practice reference is used after scoring to verify field identity. The team web app and default solver are unchanged.

See [experiment log](EXPERIMENTS.md) for results and limitations. The following sections reproduce earlier development runs.

## Reproduce

```powershell
$env:SILK_CACHE = "1"
$py = "../MLM3_Challenges/.venv/Scripts/python.exe"
& $py silk_bench.py d,3,21,21,0 d,3,11,21,0 d,3,16,21,0 d,3,0,21,0 c,3,13,21,0 c,3,7,21,0 c,3,5,21,0 c,3,0,21,0
& $py silk_bench.py d,3,11,121,0 d,3,11,121,8 d,3,16,121,8 d,3,21,121,8 c,3,7,61,0 c,3,7,61,8 c,3,5,61,8 c,3,13,61,8
& $py silk_bench.py c,9,5,21,0 c,9,0,21,0 d,9,11,121,0 d,9,0,21,0
& $py silk_bench.py c,9,5,61,8
& $py silk_report.py
& $py -m pytest -q acquisition/tests reconstruction/tests
```

Each argument specifies the task suffix, practice seed, frame count, focus window in pixels and WD shift in micrometres. Count zero uses the team's PETAR_STACK range. A nonzero count includes both endpoints from WD0 minus 60 µm to WD0, shifted together by the last argument. WD0 is the initial SmartSEM readback for that session. The final scoring grab at median WD is additional. Each invocation launches its own virtual instrument on localhost. The primary runner uses port 8463.

For the original simulator without geometry caching, omit SILK_CACHE or set it to 0. The optional cache is local to practice runs. It reuses deterministic specimen geometry only at identical scan grids and instrument geometry. Probe blur, noise, acquisition clock and official scoring are recalculated. It depends on the EDMORE version above. The production acquisition function in acquisition/silk.py has no cache or truth access.

## Acquisition and scoring

Use the task stage position, zero tilt and rotation, InLens, scan rate 5, 2048 × 1536, and 20 µm aperture. S2-c uses 15 kV and 5000×. S2-d uses 5 kV and 20000×. After setting each WD, read MAG, reapply the target MAG and verify MAG, WD, pixel size, voltage, detector and aperture before and after grabbing. Abort on mismatch. Stage XYZ excludes the SmartSEM return code. The initial scripts used the legacy metadata writer. Its XYZ records were corrected to the session start position for the fixed paper field.

The estimator is the team's reconstruction.s2 using Petar's focus_energy, peak_gauss and smooth_edge. Gaussian sigma stays at 1, smoothing lambda at 30. The only reconstruction parameter varied is window_px. Scoring uses mlm3.sem.score.score_s2 after the final validated grab. The merged image and per-pixel WD use the same recorded frame. Truth is saved only after scoring for diagnostics. The plot aligns the height offset to the reference, as the scorer does. The error colour scale saturates at ±30 µm.

Output goes to the sibling silk-results directory. Each run has frames, meta.json, score.json with the readbacks, all_in_focus.png, height_um.npy, focus_wd_mm.npy and practice-only truth_wd_m.npy. ZIPs contain only frames and metadata. The web app must use the same focus window to reproduce the local maps. The first eight runs used an earlier equivalent runner with shorter folder names. Scores may vary with noise and wall-clock overhead. These are practice results.

## Paired SE2 acquisition

The original InLens reference sets are in silk-results. Use the WD grids below to collect SE2 in the sibling silk-SE2 directory. Acquisition reads back the detector before and after every frame. The stage, WD list, aperture, image dimensions, voltage, magnification, pixel size and seed must agree exactly between each pair. The per-pixel practice reference WD must also match exactly. Comparisons stop on mismatch. Each scored run has one extra control frame. Runs use separate sessions, so shot noise and elapsed time can differ.

```powershell
$env:SILK_CACHE = "1"
$env:SILK_DETECTOR = "SE2"
$py = "../MLM3_Challenges/.venv/Scripts/python.exe"
& $py silk_bench.py c,3,5,61,8 d,3,11,121,0 c,9,5,61,8 d,9,11,121,0
if ($LASTEXITCODE) { throw "Inspect acquisition error before proceeding" }
& $py se2_compare.py
if ($LASTEXITCODE) { throw "Check paired metadata and reference maps" }
& $py se2_plot.py
if ($LASTEXITCODE) { throw "Check maps and available disk space" }
$env:SILK_DETECTOR = "InLens"
```

The single-detector rows use Petar's estimator with the settings above and the official practice scorer. Results use two specimen seeds per task. C and D have different field sizes at the same centre, so these are not four independent specimens. Clip percentage counts raw 0 and 255 values together. AIF pixels must equal the matching raw frame at the recorded WD.

Extra comparisons use saved images and report offset-corrected height RMS only. No acquisition time or official score is assigned to these variants.

- Dual-stack estimate (dual_rms_um) adds two focus energies after each is divided by its own global mean. It uses the same peak estimator and smoothing with an InLens guide.
- The mask experiment tests whether the largest-WD frame identifies exposed substrate. The reference proxy is the lowest 3 µm above the minimum in the reference map. Some low fibres may be included. Blur the last raw frame using a Gaussian with sigma 2 pixels, round to an integer and classify pixels at or below a threshold. The threshold maximises Dice on seed 3 separately for each detector and task. Keep it unchanged on seed 9. This fit uses practice truth and requires similar brightness. No reference map enters the reconstruction of seed 9.
- The detector column identifies the source of the mask. The inlens_masked_rms_um and se2_masked_rms_um columns respectively use an InLens or SE2 height map and assign masked pixels the height of the largest recorded WD. The hybrid files use SE2 plus the single largest-WD InLens frame. At masked pixels the merged image and WD map also use the last SE2 frame. This is a heuristic estimate of the substrate.
- The raw panel shows the central plane, with a shared 0–255 scale. The viewer opens locally, using relative paths to both sets. To share it, extract paired_viewer.zip and open silk-SE2/viewer.html. Maps align the global height offset for display. Their scale is 0–75 µm, with signed errors clipped at ±30 µm.
