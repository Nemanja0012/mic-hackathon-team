"""Connect to GeminiSEM: acquire on the microscope from the web app and send the result to the existing analysis.

The browser only talks to these routes; the server talks to the microscope through bench/backends.py (the EDMORE
twin by default, the harness as the other option). An acquisition is a bench run (docs/decisions/0003): same run
record, same frames, trace and meta.json, same result view and score. So every run keeps its preset, sample, seed,
parameters and per-image metadata. One acquisition at a time: a second start is answered with 409 and who is busy.
"""
from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, Field

from . import runs_api

router = APIRouter()
PRESETS_FILE = Path(__file__).with_name("presets.json")
STAGES = ("s2", "s3")


def _err(code, msg):
    return HTTPException(status_code=code, detail=msg)


def _backends():
    runs_api._bench()
    from bench import backends
    return backends


def load_presets() -> dict:
    return {k: v for k, v in json.loads(PRESETS_FILE.read_text(encoding="utf-8")).items() if k in STAGES}


def _with_params(task: str, preset: dict, solver_name: str | None = None, extra: dict | None = None) -> dict:
    """The preset with every parameter the run will use: the defaults of the algorithm (the preset's own, or the
    one the user picked), then the preset's values that this algorithm knows, then the user's values."""
    registry, _, _ = runs_api._bench()
    name = solver_name or preset["solver"]
    solver = registry.load(name)
    if not registry.supports(solver, task):
        raise ValueError("algorithm %s does not do task %s (it does %s)" % (name, task, ", ".join(solver.tasks)))
    known = dict(getattr(solver, "params", {}) or {})
    overrides = {k: v for k, v in (preset.get("params") or {}).items() if k in known}
    return {**preset, "task": task, "solver": name, "default_solver": preset["solver"], "overrides": overrides,
            "params": registry.merge_params(solver, {**overrides, **(extra or {})})}


@router.get("/api/sem/algorithms")
def algorithms(stage: str):
    """Every registered algorithm for the stage: a folder solvers/<name>/ with solver.py. Adding a folder there is
    all it takes to make an algorithm selectable; nothing else can be run."""
    if stage not in STAGES:
        raise _err(400, "stage must be s2 or s3")
    registry, _, _ = runs_api._bench()
    defaults = {p["solver"] for p in load_presets()[stage].values()}
    out = []
    for name in registry.names():
        try:
            d = registry.describe(name)
        except Exception as e:                                  # noqa: BLE001 - one broken algorithm must not hide the rest
            out.append({"name": name, "error": "%s: %s" % (type(e).__name__, e)})
            continue
        if stage.upper() in d["tasks"] or any(str(t).upper().startswith(stage.upper()) for t in d["tasks"]):
            out.append({**d, "default": name in defaults})
    return {"algorithms": out}


def busy_run() -> dict | None:
    """The acquisition that holds the microscope now (queued or running), or None."""
    _, report, run = runs_api._bench()
    now = datetime.now(timezone.utc)
    for info in report.load_runs(run.runs_dir(), None, None):
        if info.get("status") in ("queued", "running") and info.get("source") == "sem":
            try:
                age = (now - datetime.fromisoformat(info["created"])).total_seconds()
            except (KeyError, TypeError, ValueError):
                age = 0.0
            if age < runs_api.STALE_AFTER_S:
                return {k: info.get(k) for k in ("run_id", "task", "seed", "status", "created", "started")}
    return None


@router.get("/api/sem/status")
def status():
    """Is the microscope there, and is it free? While an acquisition runs the microscope is not asked again."""
    backends = _backends()
    busy = busy_run()
    if busy:
        b = backends.default()
        return {"backend": b, "label": backends.LABELS[b], "ok": True, "error": None, "busy": busy}
    return {**backends.status(), "busy": None}


@router.get("/api/sem/samples")
def samples(stage: str):
    if stage not in STAGES:
        raise _err(400, "stage must be s2 or s3")
    try:
        all_samples = _backends().samples()
    except Exception as e:                                      # noqa: BLE001 - the reason goes to the user
        raise _err(503, "The sample list could not be read from the challenge library: %s" % e)
    presets = load_presets()[stage]
    out = []
    for s in all_samples:
        tasks = [t for t, p in presets.items() if p["sample"] == s["name"]]
        if tasks:
            out.append({**s, "tasks": tasks})
    return {"samples": out}


@router.get("/api/sem/presets")
def presets(stage: str):
    if stage not in STAGES:
        raise _err(400, "stage must be s2 or s3")
    try:
        return {"presets": [_with_params(t, p) for t, p in load_presets()[stage].items()]}
    except ValueError as e:
        raise _err(500, "presets.json does not fit the solver: %s" % e)


class AcquireRequest(BaseModel):
    task: str
    seed: int = Field(3, ge=0)
    params: dict = {}
    solver: str | None = None        # the algorithm to run; None: the preset's own


@router.post("/api/sem/acquire")
def acquire(req: AcquireRequest, request: Request):
    backends = _backends()
    _, _, run = runs_api._bench()
    stage = req.task[:2].lower()
    preset = load_presets().get(stage, {}).get(req.task)
    if preset is None:
        raise _err(400, "unknown preset: %s" % req.task)
    busy = busy_run()
    if busy:
        raise _err(409, "The microscope is busy with %s (seed %s, %s). Wait for it to finish or cancel it."
                   % (busy["task"], busy["seed"], busy["status"]))
    st = backends.status()
    if not st["ok"]:
        raise _err(503, st["error"])
    if stage == "s2" and float(preset.get("aperture_um", 20)) < 20:
        raise _err(400, "preset %s asks for a %s um aperture: S2 needs 20 um or larger" % (req.task, preset["aperture_um"]))
    try:
        full = _with_params(req.task, preset, req.solver, req.params)
        if full["solver"] == "s3_tilt_series":
            from acquisition import run_s3
            run_s3.parse_views(full["params"]["views"])
            if int(full["params"]["n_focus"]) < 3:
                raise ValueError("n_focus must be at least 3: the height comes from the focus stack of the top view")
        d = run.prepare_run(full["solver"], req.task, req.seed, full["params"], backend=st["backend"])
    except ValueError as e:
        raise _err(400, str(e))
    info = run.read_run(d)
    info.update(source="sem", preset=full, sample=preset["sample"],
                microscope={k: st.get(k) for k in ("backend", "label", "host", "port")})
    run.write_run(d, info)
    fut = runs_api.bench_pool(request.app).submit(runs_api.run_job, str(d))
    fut.add_done_callback(runs_api.mark_failed_on_crash(str(d)))
    return {"run_id": info["run_id"]}


@router.post("/api/runs/{run_id}/cancel")
def cancel(run_id: str):
    _, _, run = runs_api._bench()
    d, info = runs_api._dir(run_id)
    if not run.request_cancel(d):
        raise _err(409, "run %s already ended (%s)" % (run_id, info.get("status")))
    return {"run_id": run_id, "cancel": "requested"}
