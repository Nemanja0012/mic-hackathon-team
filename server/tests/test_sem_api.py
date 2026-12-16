"""Connect to GeminiSEM routes. No microscope is used: the twin's port is one where nothing listens."""
import json

import pytest

from test_runs_api import make_run, runs_env  # noqa: F401


@pytest.fixture
def offline(monkeypatch, runs_env):  # noqa: F811
    monkeypatch.setenv("SEM_BACKEND", "edmore")
    monkeypatch.setenv("SEM_PORT", "1")
    return runs_env


def test_presets_follow_the_challenge_tasks(client, offline):
    from app.sem_api import load_presets
    from bench.env import mlm3
    mlm3()
    from mlm3.sem.score import S2_TASKS, S3_TASKS
    p = load_presets()
    assert set(p["s2"]) == set(S2_TASKS) and set(p["s3"]) == set(S3_TASKS)
    for task, T in S2_TASKS.items():
        q = p["s2"][task]
        assert (q["kv"], q["mag"], q["target_nm"]) == (T["eht_kv"], T["mag"], T["target_nm"])
        assert q["sample"] == T["specimen"] and q["aperture_um"] >= 20
    for task, T in S3_TASKS.items():
        q = p["s3"][task]
        assert (q["sample"], q["region_um"], q["tau_nm"]) == (T["specimen"], T["roi_um"], T["tau_nm"])
    got = {q["task"]: q for q in client.get("/api/sem/presets?stage=s3").json()["presets"]}
    assert got["S3-b"]["params"]["views"] == "0:0,30:0,60:0,45:90" and got["S3-b"]["params"]["relief_um"] == 10.0
    assert client.get("/api/sem/presets?stage=s9").status_code == 400


def test_samples_per_stage(client, offline):
    s2 = client.get("/api/sem/samples?stage=s2").json()["samples"]
    assert {s["name"]: s["tasks"] for s in s2} == {"tin_balls": ["S2-a", "S2-b"], "paper": ["S2-c", "S2-d"]}
    s3 = client.get("/api/sem/samples?stage=s3").json()["samples"]
    assert [s["name"] for s in s3] == ["spheres", "cubes", "fracture", "pollen"]


def test_offline_microscope_is_reported_and_nothing_starts(client, offline):
    st = client.get("/api/sem/status").json()
    assert st["ok"] is False and "not reachable" in st["error"] and st["busy"] is None
    r = client.post("/api/sem/acquire", json={"task": "S2-a", "seed": 3})
    assert r.status_code == 503 and "not reachable" in r.json()["error"]
    assert client.get("/api/runs").json()["runs"] == []
    assert client.post("/api/sem/acquire", json={"task": "S9-x"}).status_code == 400


def test_busy_and_cancel(client, offline):
    from datetime import datetime, timezone
    now = datetime.now(timezone.utc).isoformat(timespec="seconds")
    rid = make_run(offline, status="running", created=now)
    d = offline / "S2-a" / "s2_stack_baseline" / "20261215T100000Z_seed3"
    info = json.loads((d / "run.json").read_text())
    (d / "run.json").write_text(json.dumps({**info, "source": "sem"}))
    (d / "progress.json").write_text(json.dumps({"n_frames": 2, "planned_frames": 7, "step": "recording"}))
    st = client.get("/api/sem/status").json()
    assert st["ok"] is True and st["busy"]["run_id"] == rid      # busy: the microscope is not asked again
    r = client.post("/api/sem/acquire", json={"task": "S2-b", "seed": 3})
    assert r.status_code == 409 and "busy with S2-a" in r.json()["error"]
    live = client.get(f"/api/runs/{rid}").json()
    assert live["progress"]["n_frames"] == 2 and live["cancel_requested"] is False
    assert client.post(f"/api/runs/{rid}/cancel").status_code == 200 and (d / "cancel").is_file()
    assert client.get(f"/api/runs/{rid}").json()["cancel_requested"] is True
    done = make_run(offline, task="S2-b")
    assert client.post(f"/api/runs/{done}/cancel").status_code == 409
    assert client.post("/api/runs/nope/cancel").status_code == 404
