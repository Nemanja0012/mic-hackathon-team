"""Bench routes (docs/decisions/0003, section 5): list solvers, start a run, list runs, read a run and its files.

Additive: a separate router, no change to the job endpoints. Runs go through the server's worker pool, one heavy run
at a time (a lock-free queue of width one: a second start waits as `queued`)."""
from __future__ import annotations

import json
import sys
import threading
from pathlib import Path

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from . import config

router = APIRouter()
_bench_lock = None          # one heavy run at a time, across worker processes: a file lock in the runs folder


def _bench():
    root = str(config.REPO_ROOT)
    if root not in sys.path:
        sys.path.insert(0, root)
    from bench import registry, report, run
    return registry, report, run


def run_job(run_dir: str) -> None:
    """Worker-process entry: wait for the single bench slot, then play the episode."""
    import fcntl
    _, _, run = _bench()
    lock = Path(run.runs_dir()) / ".bench.lock"
    lock.parent.mkdir(parents=True, exist_ok=True)
    with open(lock, "w") as f:
        fcntl.flock(f, fcntl.LOCK_EX)
        run.execute_run(run_dir)


class StartRequest(BaseModel):
    solver: str
    task: str
    seed: int = Field(3, ge=0)
    params: dict = {}


def _err(code, msg):
    return HTTPException(status_code=code, detail=msg)


@router.get("/api/solvers")
def solvers():
    registry, _, _ = _bench()
    return {"solvers": [registry.describe(n) for n in registry.names()]}


@router.post("/api/runs/start")
def start(req: StartRequest, request: Request):
    registry, _, run = _bench()
    try:
        d = run.prepare_run(req.solver, req.task, req.seed, req.params)
    except ValueError as e:
        raise _err(400, str(e))
    request.app.state.pool.submit(run_job, str(d))
    return {"run_id": run.read_run(d)["run_id"]}


def _summary(info):
    keys = ("run_id", "task", "seed", "solver", "status", "score", "instrument_time_s", "wall_time_s", "cost",
            "created", "params")
    return {k: info.get(k) for k in keys}


@router.get("/api/runs")
def list_runs(task: str | None = None, solver: str | None = None):
    _, report, run = _bench()
    runs = report.load_runs(run.runs_dir(), [task] if task else None, solver)
    runs.sort(key=lambda i: i.get("created") or "", reverse=True)
    return {"runs": [_summary(i) for i in runs]}


def _dir(run_id):
    _, _, run = _bench()
    d = run.run_dir_of(run_id)
    info = run.read_run(d) if d else None
    if info is None:
        raise _err(404, f"unknown run: {run_id}")
    return d, info


@router.get("/api/runs/{run_id}")
def get_run(run_id: str):
    return _dir(run_id)[1]


@router.get("/api/runs/{run_id}/files/{path:path}")
def run_file(run_id: str, path: str):
    d, info = _dir(run_id)
    f = (d / path).resolve()
    if not f.is_relative_to(d.resolve()) or not f.is_file() or f.name.endswith(".tmp"):
        raise _err(404, f"no file {path} in run {run_id}")
    headers = {"Cache-Control": "public, max-age=31536000, immutable"} if info["status"] in ("done", "failed") \
        else {"Cache-Control": "no-store"}
    return FileResponse(f, headers=headers)
