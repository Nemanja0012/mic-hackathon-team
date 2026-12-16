"""Exam mode (bench/exam.py) without a twin: run folders, seed rules, the organisers' result mapped to run.json."""
import json
import socket
import types

import pytest

from bench import eval as ev
from bench import exam, run
from conftest import needs_mlm3

SOLUTION = '''S2_SOLVER = "s2_subframe_fit"
S3_SOLVER = "s3_topview_baseline"
def solve_s2(session):
    raise NotImplementedError
'''


@pytest.fixture
def solution(tmp_path):
    p = tmp_path / "solution.py"
    p.write_text(SOLUTION)
    return p


def test_solution_solvers_read_without_import(solution):
    assert exam.solution_solvers(solution) == {"S2_SOLVER": "s2_subframe_fit", "S3_SOLVER": "s3_topview_baseline"}


def test_prepare_exam_run(solution, tmp_path):
    d = exam.prepare_exam_run(solution, "S2-a", 800, tmp_path / "runs")
    info = run.read_run(d)
    assert info["mode"] == "exam" and info["split"] == "val" and info["status"] == "queued"
    assert info["time_limit_s"] == 5400.0 and info["backend"] == "edmore"
    assert run.run_id_parts(info["run_id"])[1:] == ("S2-a", "exam", 800)
    assert d.parent.name == "exam" and d.parent.parent.name == "S2-a"


def test_exam_seed_rules(solution, tmp_path):
    for bad in (1000, -1):
        with pytest.raises(ValueError, match="practice seed"):
            exam.prepare_exam_run(solution, "S2-a", bad, tmp_path)
    with pytest.raises(ValueError, match="reserved"):
        exam.prepare_exam_run(solution, "S2-a", 950, tmp_path)
    exam.prepare_exam_run(solution, "S2-a", 950, tmp_path, allow_reserved=True)


def test_free_ports_skip_busy_ones():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        busy = s.getsockname()[1]
        ports = exam.free_ports(2, start=busy, step=1)
        assert busy not in ports and len(ports) == 2


def _fake_evaluate(result):
    def run_seed(solution, task, seed, backend, out_dir, time_limit_s, allow_secret, queue):
        queue.put(("started", 0.0))
        queue.put(("result", dict(result, task=task, seed=seed)))
    return types.SimpleNamespace(run_seed=run_seed)


@needs_mlm3
def test_execute_exam_maps_the_organisers_result(solution, tmp_path, monkeypatch):
    monkeypatch.setattr(exam, "load_evaluate", lambda: _fake_evaluate(
        {"backend": "edmore", "score": 0.2, "in_focus_fraction": 1.0, "height_rms_nm": 300.0, "time_s": 45.0,
         "aperture_um": 20.0, "wall_s": 44.0, "instrument_s": 45.0}))
    d = exam.prepare_exam_run(solution, "S2-a", 800, tmp_path)
    info = exam.execute_exam(d, 18300)
    assert info["status"] == "done" and info["score"]["score"] == 0.2
    assert info["instrument_time_s"] == 45.0 and info["solve_wall_s"] == 44.0
    assert json.loads((d / "exam_result.json").read_text())["backend"] == "edmore"
    assert ev.episode_score(info) == 0.2


@needs_mlm3
def test_execute_exam_refuses_a_harness_fallback(solution, tmp_path, monkeypatch):
    monkeypatch.setattr(exam, "load_evaluate", lambda: _fake_evaluate({"backend": "harness", "score": 0.3}))
    info = exam.execute_exam(exam.prepare_exam_run(solution, "S2-a", 800, tmp_path), 18300)
    assert info["status"] == "failed" and "not on the twin" in info["error"]
    assert ev.episode_score(info) == 0.0


@needs_mlm3
def test_execute_exam_keeps_the_solution_error(solution, tmp_path, monkeypatch):
    monkeypatch.setattr(exam, "load_evaluate", lambda: _fake_evaluate(
        {"backend": "edmore", "score": 0.0, "error": "NotImplementedError: ", "traceback": "Traceback ..."}))
    d = exam.prepare_exam_run(solution, "S2-a", 800, tmp_path)
    info = exam.execute_exam(d, 18300)
    assert info["status"] == "failed" and "NotImplementedError" in info["error"]
    assert (d / "error.txt").is_file()


def test_exam_workers_leave_room_for_the_twin(monkeypatch):
    monkeypatch.setattr(ev, "total_ram_gb", lambda: 13.0)
    monkeypatch.setattr(ev.os, "cpu_count", lambda: 32)
    assert ev.default_workers(exam.PEAK_GB, 2 * ev.CORES_PER_EPISODE) == 2
    monkeypatch.setattr(ev, "total_ram_gb", lambda: 2000.0)
    monkeypatch.setattr(ev.os, "cpu_count", lambda: 192)
    assert ev.default_workers(exam.PEAK_GB, 2 * ev.CORES_PER_EPISODE) == 12
