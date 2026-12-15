# 0003: Solvers, runs and the bench

Date: 2026-12-15
Decided by: proposed by Boris, needs a Slack `DECISION` post and reviewer-merger approval
Status: proposed

## Context

We want to try many ways to solve S2 and S3, from a plain focus stack to trained models and LLM agents. Each one
must get a number from the same evaluation, and each one must be easy to look at on a single example.

The current contracts in `INTERFACES.md` split the work into acquisition (take frames) and reconstruction (turn a
fixed frame set into a result). That split fits a classical pipeline. It does not fit a solver that decides what to
image next from what it has seen, and an LLM agent does exactly that. It also gives the web app only the frame set
and the result, not the decisions and the time that produced them, and time is part of the score.

`acquisition/run_s2.py` already has the right shape: `run(s)` gets a session, does everything, returns the result.
This proposal names that shape and builds the evaluation and the viewer around it.

## Reframing

A solver is a policy that plays one episode on the microscope, not a function of frames.

- **Episode**: one task and one seed. The solver gets a metered, logged microscope and returns a submission.
- **Submission**: what the score function needs. S2: image, focus WD and height per pixel. S3: a PLY model.
- **Run record**: everything the episode left behind, written to disk: settings, every instrument call, every frame,
  the submission, the score, the cost. The bench writes it, not the solver.

Three things stay separate: the solver decides, the bench measures, the viewer shows. Evaluation is many run
records aggregated. "Try it on one example" is opening one run record, or watching one run live on a twin.

## Decision (proposed)

### 1. Episode and instrument

```python
# bench/episode.py
class Episode:
    task: str            # "S2-a" ... "S3-d"
    seed: int
    spec: dict           # the task's row of S2_TASKS / S3_TASKS (kV, mag, target, ROI, tau)
    scope               # the microscope, see below
    clock_s: float       # instrument time so far (this is what the score uses)
    workdir: Path        # scratch space for the solver
    def log(self, event: str, **fields) -> None   # free-form notes into the trace
```

`ep.scope` is a wrapper around the session's SmartSEM object. It passes through `Get`, `Set`, `Execute`,
`MoveStage`, `GetStagePosition` and `Grab`, plus the helpers `grab()`, `set_kv()`, `move_stage()`,
`goto_region()`, `image_angle_deg()`, `view_to_region()`. Each call is written to the trace with the clock before
and after. Each grabbed frame is saved to the run record.

It refuses the calls that read hidden state, because they do not exist on the real microscope and secret seeds
have no truth: `TwinTruth`, `TwinLastTruth`, `TwinProbe`, `TwinColumn`, `TwinSet`, `TwinRandomize`, and the
`mlm3` functions `last_truth`, `s3_truth`, `Session.truth`. A static check over `solvers/` looks for the same names.

### 2. Solver

```python
# solvers/<name>/solver.py
class Solver:
    name = "s2_stack_baseline"
    tasks = ("S2",)                 # "S2", "S3" or both
    params = {"step_factor": 1.0}   # defaults; the bench and the viewer can override them
    def solve(self, ep: Episode, params: dict) -> dict: ...
```

Return value: S2 `{"image": uint8, "focus_wd_mm": float32, "height_um": float32}` (same arrays as today's
`reconstruct`); S3 `{"model_path": str}` (PLY in µm, frame as in `INTERFACES.md`). Rule for S2: the last grabbed
frame must be the task field, because `score_s2` reads it. The bench checks the shape and fails the run otherwise.

Each solver folder has a short `README.md`: idea, parameters, typical instrument time and, for agents, typical cost.
A classical solver can stay a thin wrapper around `acquisition/` and `reconstruction/`, so their contracts remain
as building blocks.

### 3. Run record

Not in git (`runs/` goes in `.gitignore`); share interesting runs through Drive.

```
runs/<task>/<solver>/<UTC time>_seed<seed>/
  run.json           solver, git commit, params, task, seed, backend, status, error,
                     instrument_time_s, wall_time_s, score (all fields from score_s2 / score_s3),
                     cost (LLM tokens in and out, USD; zero for code solvers)
  trace.jsonl        one line per event: instrument call (name, args, result summary, clock before and after,
                     frame file if any), solver note, agent message or tool call
  frames/, meta.json the frame set, in the format of INTERFACES.md (kind "episode" when mixed)
  result/            S2: image.png, height_um.npy, focus_wd_mm.npy, height_preview.png
                     S3: model.ply, model_lod.ply
  diagnostics/       written by the bench on practice seeds only:
                     S2: height error map, in-focus mask; S3: model coloured by distance to the truth, P and R
  agent/             agents only: system prompt, full transcript
```

### 4. Bench

```sh
python -m bench.run --solver s2_stack_baseline --tasks S2-a,S2-b,S2-c,S2-d --seeds dev --backend harness
python -m bench.report --tasks S2 --out runs/leaderboard.md
```

Seed sets: `smoke` = [3], `dev` = [0..4], `holdout` = [500..509] (run rarely, numbers for the paper).
The bench opens the session, runs the solver, scores the submission with the organizers' functions, writes the
diagnostics and the run record. The report gives one table per task: mean score, its parts (in-focus fraction and
height RMS, or P and R), instrument time, wall time and cost, per solver and parameter set. Rows we keep also go
into `docs/EXPERIMENTS.md`.

Official numbers come from the harness (option B): its clock counts only instrument time. As we read the spec, on
option A the clock is wall time, so a slow solver or an LLM thinking would pay for it there. We report wall time
separately and ask the organizers which clock the secret seeds use.

### 5. Viewer

Two ways to look at one example:

- **Replay** a run record. First version: `python -m bench.report --html <run folder>` writes one static page:
  the timeline of instrument calls (WD, tilt, kV over the clock) with frame thumbnails, the result (S2 image and
  height map, S3 model in a 3D viewer), the score, the diagnostics and, for agents, the transcript next to the
  timeline. No server needed.
- **Live**: run the solver with `--backend twin --port 8300` on the team server and watch the twin page
  (`twin1`, `twin2`). The trace is written as it happens, so the replay page can refresh.

Later the web app can list runs (`GET /api/runs`, `GET /api/runs/{id}`, files as today). That is an additive change
for the frontend role to decide.

## How the two extreme baselines fit

**a) Simplest code solver.** `solvers/s2_stack_baseline` calls `acquisition.run_s2.run` with the episode's scope.
No algorithm change. `solvers/s3_topview_baseline` takes an S2-style stack at 0 degrees and turns it into a mesh with
`heightmap_mesh`. Both give the first leaderboard rows.

**b) LLM agent with a prompt.** `solvers/llm_agent` (one solver, one prompt file per task, provider set in params:
Claude, GPT or Gemini). Its tools:

- the instrument: get, set, execute, move stage, go to region, grab (returns a small thumbnail to the model and a
  frame id; the full frame stays on disk);
- `python`: runs code in a separate process with numpy and scipy, with the grabbed frames available by id and
  without `mlm3` on the path, so the agent can compute a fused image, a height map or a mesh;
- `submit`: hands over the result arrays or the PLY.

Limits in params: maximum tool calls, tokens and instrument time. API keys come from environment variables, never
from the repo. The agent must not get the twin's MCP server directly: it has a `ground_truth` tool and bypasses
the meter.

Both baselines produce the same run record, so the same report and the same replay page work for both.

## Relation to the team plan

The team plan for 3.23 (Google Doc "Challenge 3.23: SEM Surface Reconstruction" in the shared Drive) describes one
classical workflow per task and a web app. It fits this contract as a special case, with no conflict:

| In the plan | Here |
|---|---|
| S2 focus-stacking baseline on S2-a | `solvers/s2_stack_baseline` (wraps `acquisition/run_s2.py`) |
| S3 tilt series on S3-b, features plus known geometry, then a dense PLY | `solvers/s3_tilt_baseline` |
| Track in-focus fraction, height RMS, P and R, instrument time | columns of the bench report |
| Report acquisition and processing time separately | `instrument_time_s` and `wall_time_s` in `run.json` |
| Optional: fewer WD steps or views, InLens vs SE2 | the same solver run with different `params`; the report compares them |
| Optional: high-magnification detail for S3 | a parameter or a separate solver, scored the same way |
| Simulator truth only for evaluation | the instrument wrapper blocks truth calls inside solvers |
| First milestone: S2-a and S3-b with a score, web demo on both uploads | `bench.run --seeds smoke` on S2-a and S3-b, plus the existing web app |

Three notes from the first S2 numbers in `docs/EXPERIMENTS.md` that the plan does not cover yet:

1. **Height accuracy decides S2, not frame count.** On S2-a (seed 3) the score is 0.948 in focus x
   1/(1 + 1693 nm / 100 nm) x 1/(1 + 33 s / 600 s): the height term costs a factor of 18, the time term 5 %. On S2-c
   the height term costs a factor of 247. "Sharpest frame, its WD is the height" gives the height only to the WD
   step, so the main S2 work is a finer height: interpolate the sharpness peak between frames, sample more densely
   where needed, possibly add stereo or the aBSD.
2. **Fewer images can win at most a few percent.** At 30 to 50 s the time factor is already 0.92 to 0.95 (S2) and
   S3 allows 1800 s. More frames, a smaller WD step, are cheap and can help a lot: S2-b had only 9.6 % of pixels in
   focus with a 2 µm step.
3. **One upload format.** The plan suggests "a ZIP of images with a CSV". `INTERFACES.md` already defines the frame
   set with `meta.json`, and the web app backend reads a ZIP of that. We keep the frame set and do not add a CSV.

Continuous tilt (frames during stage motion) is worth a 10-minute check before anyone builds on it. We have not
seen motion during a frame in the harness code, where a stage move looks like a single timed event.

## Consequences

- New folders: `bench/` (episode, instrument wrapper, run, report, viewer) and `solvers/` (one folder per solver,
  each owned by its author).
- `acquisition/` and `reconstruction/` keep their contracts and become parts that solvers reuse.
- `INTERFACES.md` gets three new sections (Solver, Run record, Bench CLI) after the `DECISION` post. Nothing
  existing changes.
- The web app keeps its API. Showing run records is optional and later.
- `.gitignore` gets `runs/`.

## Alternatives considered

- **Keep acquisition and reconstruction as the only contract.** Fine for classical pipelines, but an agent or an
  adaptive solver does not fit, and the viewer cannot show how the time was spent.
- **Solver as a function of a fixed frame bank** (offline replay). Fast to evaluate, and worth adding later as a
  backend of the same `Episode` (a frame bank that answers `Grab` from disk). Not the main contract, because the
  agent and adaptive solvers must choose their own frames.
- **Give agents the twin's MCP server.** Fastest to set up, but it exposes the truth and is not metered.

## Open questions

1. Who owns `bench/`? Suggestion: the acquisition pair, since the instrument wrapper sits next to their code.
2. Which clock do the organizers use for the secret seeds (harness or twin wall time)?
3. Budget and keys for LLM runs, and which providers we try first.
4. Does the frontend pair want run records in the web app, or is the static replay page enough for the demo?

## First steps if accepted

1. `bench/episode.py` with the metered, logged instrument, `bench/run.py`, and `solvers/s2_stack_baseline`.
   Done when `smoke` on S2-a writes a run record whose score matches `python -m acquisition.run_s2 S2-a 3 harness`.
2. Static replay page.
3. `solvers/s3_topview_baseline` as a quick floor, then `solvers/s3_tilt_baseline` from the team plan (S3-b).
4. `solvers/llm_agent` with one provider, on `smoke` only at first.
