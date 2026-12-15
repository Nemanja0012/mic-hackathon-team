# Role: reconstruction

## Mission

Turn frame sets into the best height map (S2) and 3D model (S3), with the fewest frames. Most of the score is decided here.

## Owns (may edit)

- `reconstruction/`

## Never touches

- `acquisition/`, `client/`, `server/`, `INTERFACES.md`

## Inputs it depends on

- Frame sets from acquisition. Until they exist, use the example notebook in the challenge repo to make your own.

## Outputs it provides

- `reconstruction/s2.py` and `reconstruction/s3.py` as defined in `INTERFACES.md`.

## How it works

1. Run the example notebook, read the scoring code and the literature list in the spec. Write a one paragraph summary of each method.
2. S2 baseline: sharpest frame per pixel, working distance as height. Score it. Then refine between frames and tune.
3. Find where the baseline fails (flat regions, edges, noise) and fix the worst first. A small learned model trained on microscope data with truth is allowed.
4. S3 baseline: height map turned into a mesh with `heightmap_mesh`. Score it. Then use tilt series.
5. Log every run in `docs/EXPERIMENTS.md`. Hold out seeds you never tune on.

## Pairing

The coder builds the algorithms. The first-timer reads papers, writes method summaries, looks at output images, reports what looks wrong and logs runs.

## Definition of done

- [ ] `reconstruct` works on all four S2 tasks and all four S3 tasks
- [ ] Scores come from the official scoring functions
- [ ] Final numbers come from seeds that were never tuned on
- [ ] Someone else can reproduce the result from the README in `reconstruction/`

## Escalate to the human when

- A method needs more frames or time than the score can afford
- Data does not match the spec
