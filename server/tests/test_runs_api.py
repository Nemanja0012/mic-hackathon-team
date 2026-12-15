import json
import time
import sys

import pytest

from app import config


@pytest.fixture
def runs_env(tmp_path, monkeypatch):
    monkeypatch.setenv("BENCH_RUNS_DIR", str(tmp_path / "runs"))
    sys.path.insert(0, str(config.REPO_ROOT))
    return tmp_path / "runs"


def make_run(root, task="S2-a", solver="s2_stack_baseline", seed=3, status="done"):
    stamp = "20261215T100000Z"
    d = root / task / solver / f"{stamp}_seed{seed}"
    (d / "result").mkdir(parents=True)
    (d / "result" / "image.png").write_bytes(b"png")
    info = {"run_id": f"{stamp}_{task}_{solver}_seed{seed}", "task": task, "solver": solver, "seed": seed,
            "status": status, "score": {"score": 0.05}, "created": "2026-12-15T10:00:00+00:00", "params": {}}
    (d / "run.json").write_text(json.dumps(info))
    return info["run_id"]


def test_solvers(client, runs_env):
    names = {s["name"]: s for s in client.get("/api/solvers").json()["solvers"]}
    assert names["s2_stack_baseline"]["params"] == {"step_factor": 1.0}
    assert names["s3_topview_baseline"]["tasks"] == ["S3"]


def test_list_get_files(client, runs_env):
    rid = make_run(runs_env)
    make_run(runs_env, task="S2-b")
    assert len(client.get("/api/runs").json()["runs"]) == 2
    assert [r["run_id"] for r in client.get("/api/runs?task=S2-a").json()["runs"]] == [rid]
    assert client.get(f"/api/runs/{rid}").json()["status"] == "done"
    r = client.get(f"/api/runs/{rid}/files/result/image.png")
    assert r.status_code == 200 and r.content == b"png" and "immutable" in r.headers["cache-control"]
    assert client.get(f"/api/runs/{rid}/files/../../run.json").status_code in (404,)
    assert client.get(f"/api/runs/{rid}/files/nope.png").status_code == 404
    assert client.get("/api/runs/bogus").status_code == 404


def test_running_files_not_cached(client, runs_env):
    rid = make_run(runs_env, status="running")
    assert client.get(f"/api/runs/{rid}/files/result/image.png").headers["cache-control"] == "no-store"


def test_start_validates(client, runs_env):
    assert client.post("/api/runs/start", json={"solver": "nope", "task": "S2-a"}).status_code == 400
    assert client.post("/api/runs/start", json={"solver": "s2_stack_baseline", "task": "S3-a"}).status_code == 400
    r = client.post("/api/runs/start", json={"solver": "s2_stack_baseline", "task": "S2-a", "params": {"x": 1}})
    assert r.status_code == 400
