"""Run record: run.json, trace, meta, failure cases, report. Uses a fake session, no harness."""
import json

import pytest

from bench import registry, report, run
from conftest import FakeSession


@pytest.fixture
def fake_backend(monkeypatch, solvers_dir):
    monkeypatch.setattr(run, "open_session", lambda task, seed, backend="harness": FakeSession(task, seed))
    monkeypatch.setattr(run, "task_spec", lambda t: {"store": 2, "mag": 40000.0})
    monkeypatch.setattr(run, "_save_s2_diagnostics", lambda *a: {})
    monkeypatch.setattr("mlm3.sem.score.score_s2", lambda s, h, w: {"score": 0.5, "time_s": s.clock_s,
                                                                  "in_focus_fraction": 1.0, "height_rms_nm": 0.0})
    return solvers_dir


def test_done_run_record(fake_backend):
    info = run.run_one("fake_s2", "S2-a", 3, {"n": 2})
    assert info["status"] == "done", info["error"]
    d = run.run_dir_of(info["run_id"])
    assert (d / "trace.jsonl").is_file() and (d / "result" / "image.png").is_file()
    assert (d / "thumbs" / "002.jpg").is_file()
    meta = json.loads((d / "meta.json").read_text())
    assert len(meta["frames"]) == 3 and info["n_frames"] == 3
    assert info["score"]["score"] == 0.5 and info["instrument_time_s"] == 7.0
    lo, hi = info["color_ranges"]["height_um"]                      # the viewer draws its colour legend from this
    assert lo <= hi
    assert run.read_run(d)["status"] == "done"
    names = [json.loads(l)["name"] for l in (d / "trace.jsonl").read_text().splitlines()]
    assert names[0] == "start" and names[-1] == "end"


def test_truth_access_fails_run(fake_backend):
    info = run.run_one("fake_s2", "S2-a", 3, {"cheat": True})
    assert info["status"] == "failed" and "TruthAccessError" in info["error"]
    assert (run.run_dir_of(info["run_id"]) / "error.txt").is_file()


def test_last_frame_must_be_task_field(fake_backend):
    info = run.run_one("fake_s2", "S2-a", 3, {"last_store": "1024 * 768"})
    assert info["status"] == "failed" and "task field" in info["error"]


def test_bad_requests(fake_backend):
    with pytest.raises(ValueError):
        run.prepare_run("fake_s2", "S3-a", 3)            # solver does not do S3
    with pytest.raises(ValueError):
        run.prepare_run("fake_s2", "S2-a", 3, {"nope": 1})
    with pytest.raises(ValueError):
        run.prepare_run("../x", "S2-a", 3)


def test_only_practice_seeds(fake_backend):
    for bad in (1000, 5000, -1):
        with pytest.raises(ValueError, match="practice seed"):
            run.prepare_run("fake_s2", "S2-a", bad)
    run.prepare_run("fake_s2", "S2-a", 899)               # the last test seed is fine


def test_reserved_seeds_need_a_flag(fake_backend):
    with pytest.raises(ValueError, match="reserved"):
        run.prepare_run("fake_s2", "S2-a", 900)
    d = run.prepare_run("fake_s2", "S2-a", 999, allow_reserved=True)
    assert run.read_run(d)["split"] == "reserved"


def test_seed_sets_and_run_id():
    assert run.parse_seeds("smoke") == [3] and run.parse_seeds("dev") == [0, 1, 2, 3, 4]
    assert run.parse_seeds("holdout") == list(range(500, 510))
    assert run.parse_seeds("val-fast") == list(range(800, 810))
    assert run.parse_seeds("val") == list(range(800, 850)) and run.parse_seeds("test") == list(range(850, 900))
    assert [run.split_of(s) for s in (0, 799, 800, 849, 850, 899, 900, 999, 1000)] == \
        ["train", "train", "val", "val", "test", "test", "reserved", "reserved", None]
    assert set(run.SEED_SETS["val-fast"]) <= set(run.SPLITS["val"])
    assert run.run_id_parts("20261215T113119Z_S2-a_s2_stack_baseline_seed3") == ("20261215T113119Z", "S2-a",
                                                                                 "s2_stack_baseline", 3)
    assert run.run_id_parts("../../etc") is None


def test_report(fake_backend):
    run.run_one("fake_s2", "S2-a", 3, {})
    rows = [report.row(i) for i in report.load_runs(run.runs_dir())]
    md = report.markdown(rows)
    assert "## S2-a" in md and "fake_s2" in md and "0.5" in md
