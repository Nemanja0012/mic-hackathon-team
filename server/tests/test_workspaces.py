"""Workspaces, export and import, cleanup, and the 3D viewer files (decision 0005).

Written before the code. They fail until `app/workspaces.py` and the `/api/workspaces` routes exist.
Each test is one thing the user does or one rule from the decision.
"""
import io
import json
import os
import time
import zipfile

import numpy as np
import pytest

from test_api import frame_set_zip, wait_done


# ---------- helpers ----------

def sample_zip(i, kind="focus_stack", n=3):
    """A small frame set that differs per i, so each upload is its own job."""
    return frame_set_zip(kind=kind, wds=[5.0 + i * 0.01 + k * 0.002 for k in range(n)])


def new_ws(client):
    r = client.post("/api/workspaces")
    assert r.status_code == 201
    return r.json()["workspace_id"]


def add(client, wid, i, kind="s2", name=None, params=None):
    data = {"kind": kind}
    if name:
        data["name"] = name
    if params is not None:
        data["params"] = json.dumps(params)
    z = sample_zip(i, kind="focus_stack" if kind == "s2" else "tilt_series")
    r = client.post(f"/api/workspaces/{wid}/samples", data=data, files={"file": (f"sample{i}.zip", z)})
    assert r.status_code == 201, r.text
    return r.json()


def get_ws(client, wid):
    r = client.get(f"/api/workspaces/{wid}")
    assert r.status_code == 200, r.text
    return r.json()


def wait_ws_done(client, wid, timeout=120):
    t0 = time.time()
    while time.time() - t0 < timeout:
        ws = get_ws(client, wid)
        if all(s["status"] in ("done", "failed") for s in ws["samples"]):
            return ws
        time.sleep(0.2)
    raise AssertionError("workspace samples did not finish")


def export(client, wid):
    r = client.get(f"/api/workspaces/{wid}/export")
    assert r.status_code == 200, r.text
    return r.content


def import_zip(client, data):
    return client.post("/api/workspaces/import", files={"file": ("ws.zip", data)})


def rezip(data, change):
    """Copy a zip, letting change(name, bytes) return new bytes, or None to drop the entry."""
    out = io.BytesIO()
    with zipfile.ZipFile(io.BytesIO(data)) as src, zipfile.ZipFile(out, "w") as dst:
        for info in src.infolist():
            b = change(info.filename, src.read(info.filename))
            if b is not None:
                dst.writestr(info.filename, b)
    return out.getvalue()


def ws_count():
    from app import config
    d = config.DATA_DIR / "workspaces"
    return len(list(d.glob("*.json"))) if d.is_dir() else 0


# ---------- opening the site ----------

def test_new_workspace_is_empty_with_random_id(client):
    a, b = new_ws(client), new_ws(client)
    assert a != b
    assert len(a) >= 16 and a.isalnum()
    ws = get_ws(client, a)
    assert ws["workspace_id"] == a and ws["samples"] == []
    assert ws["bytes"] == 0 and ws["limit_bytes"] > 0


@pytest.mark.parametrize("bad", ["nope", "0" * 40, "..%2F..%2Fetc", "a b"])
def test_unknown_or_bad_workspace_id_is_404(client, bad):
    assert client.get(f"/api/workspaces/{bad}").status_code == 404
    assert client.post(f"/api/workspaces/{bad}/ping").status_code == 404
    assert client.get(f"/api/workspaces/{bad}/export").status_code == 404


def test_workspace_json_is_never_cached(client):
    wid = new_ws(client)
    assert client.get(f"/api/workspaces/{wid}").headers["cache-control"] == "no-store"
    assert client.get(f"/api/workspaces/{wid}/export").headers["cache-control"] == "no-store"


# ---------- uploading 16, then 17 and 18 ----------

def test_sixteen_then_two_more_are_all_kept_in_order(client):
    wid = new_ws(client)
    for i in range(16):
        add(client, wid, i, name=f"sample {i + 1}")
    assert len(get_ws(client, wid)["samples"]) == 16
    add(client, wid, 16, name="sample 17")
    add(client, wid, 17, name="sample 18")
    ws = wait_ws_done(client, wid)
    assert [s["name"] for s in ws["samples"]] == [f"sample {i + 1}" for i in range(18)]
    assert all(s["status"] == "done" for s in ws["samples"])
    assert len({s["sample_id"] for s in ws["samples"]}) == 18
    assert len({s["job_id"] for s in ws["samples"]}) == 18
    assert ws["bytes"] > 0


def test_sample_name_defaults_to_file_name(client):
    wid = new_ws(client)
    add(client, wid, 100)
    assert get_ws(client, wid)["samples"][0]["name"].startswith("sample100")


def test_same_upload_in_two_workspaces_is_one_job(client):
    a, b = new_ws(client), new_ws(client)
    ja = add(client, a, 200)["job_id"]
    wait_done(client, ja)
    jb = add(client, b, 200)["job_id"]
    assert ja == jb
    assert get_ws(client, b)["samples"][0]["status"] == "done"  # nothing computed again


def test_bad_upload_is_refused_and_not_added(client):
    wid = new_ws(client)
    r = client.post(f"/api/workspaces/{wid}/samples", data={"kind": "s2"}, files={"file": ("x.zip", b"not a zip")})
    assert r.status_code == 400
    assert get_ws(client, wid)["samples"] == []


def test_workspace_space_limit(client, monkeypatch):
    from app import config
    wid = new_ws(client)
    add(client, wid, 300)
    used = get_ws(client, wid)["bytes"]
    monkeypatch.setattr(config, "WORKSPACE_MAX_MB", used / (1024 * 1024))  # full now
    z = sample_zip(301)
    r = client.post(f"/api/workspaces/{wid}/samples", data={"kind": "s2"}, files={"file": ("s.zip", z)})
    assert r.status_code == 413
    assert len(get_ws(client, wid)["samples"]) == 1


# ---------- working on samples ----------

def test_delete_one_sample_keeps_the_rest(client):
    wid = new_ws(client)
    ids = [add(client, wid, 400 + i)["sample_id"] for i in range(3)]
    assert client.delete(f"/api/workspaces/{wid}/samples/{ids[1]}").status_code == 204
    assert [s["sample_id"] for s in get_ws(client, wid)["samples"]] == [ids[0], ids[2]]
    assert client.delete(f"/api/workspaces/{wid}/samples/{ids[1]}").status_code == 404


def test_rerun_with_other_settings_adds_a_sample(client):
    wid = new_ws(client)
    first = add(client, wid, 500)
    wait_done(client, first["job_id"])
    r = client.post(f"/api/workspaces/{wid}/samples/{first['sample_id']}/rerun", json={"params": {"window_px": 31}})
    assert r.status_code == 201
    second = r.json()
    assert second["job_id"] != first["job_id"]
    ws = wait_ws_done(client, wid)
    assert [s["sample_id"] for s in ws["samples"]] == [first["sample_id"], second["sample_id"]]
    assert client.get(f"/api/jobs/{second['job_id']}").json()["params"]["window_px"] == 31


# ---------- pings and cleanup ----------

def test_ping(client):
    wid = new_ws(client)
    r = client.post(f"/api/workspaces/{wid}/ping")
    assert r.status_code == 204 and r.headers["cache-control"] == "no-store"


def test_workspace_without_pings_is_deleted_with_its_jobs(client):
    from app import jobs, workspaces
    wid = new_ws(client)
    job = add(client, wid, 600)["job_id"]
    wait_done(client, job)
    client.post(f"/api/workspaces/{wid}/ping")
    # one hour later, grace 120 min: still there
    workspaces.cleanup(120, now=time.time() + 3600)
    assert client.get(f"/api/workspaces/{wid}").status_code == 200
    # three hours later: gone, and its job too
    assert workspaces.cleanup(120, now=time.time() + 3 * 3600) >= 1
    assert client.get(f"/api/workspaces/{wid}").status_code == 404
    assert not jobs.job_dir(job).exists()


def test_job_shared_with_a_live_workspace_survives(client):
    from app import jobs, workspaces
    old, live = new_ws(client), new_ws(client)
    job = add(client, old, 700)["job_id"]
    wait_done(client, job)
    assert add(client, live, 700)["job_id"] == job
    client.post(f"/api/workspaces/{live}/ping")
    # make `old` look abandoned since 2000
    path = workspaces.path(old)
    st = json.loads(path.read_text())
    st["last_ping"] = st["created"] = "2000-01-01T00:00:00+00:00"
    path.write_text(json.dumps(st))
    workspaces.cleanup(120)
    assert client.get(f"/api/workspaces/{old}").status_code == 404
    assert client.get(f"/api/workspaces/{live}").status_code == 200
    assert jobs.job_dir(job).exists()


def test_old_job_used_by_live_workspace_is_not_removed_by_job_ttl(client):
    from app import jobs
    wid = new_ws(client)
    job = add(client, wid, 800)["job_id"]
    wait_done(client, job)
    old = time.time() - 10 * 24 * 3600
    os.utime(jobs.job_dir(job), (old, old))
    jobs.cleanup(1)
    assert jobs.job_dir(job).exists()
    assert get_ws(client, wid)["samples"][0]["status"] == "done"


def test_delete_workspace(client):
    from app import jobs
    wid = new_ws(client)
    job = add(client, wid, 900)["job_id"]
    wait_done(client, job)
    assert client.delete(f"/api/workspaces/{wid}").status_code == 204
    assert client.get(f"/api/workspaces/{wid}").status_code == 404
    assert not jobs.job_dir(job).exists()
    assert client.delete(f"/api/workspaces/{wid}").status_code == 404


# ---------- export and import ----------

def test_export_has_everything_to_carry_on(client):
    wid = new_ws(client)
    a = add(client, wid, 1000, name="first")
    b = add(client, wid, 1001, name="second")
    wait_ws_done(client, wid)
    data = export(client, wid)
    with zipfile.ZipFile(io.BytesIO(data)) as zf:
        names = set(zf.namelist())
        head = json.loads(zf.read("workspace.json"))
        assert head["format"] == "sem-workspace" and head["version"] == 1
        from app import config
        assert head["pipeline_version"] == config.PIPELINE_VERSION
        assert [s["name"] for s in head["samples"]] == ["first", "second"]
        for s in (a, b):
            sid = s["sample_id"]
            assert f"samples/{sid}/job.json" in names
            assert f"samples/{sid}/input/meta.json" in names  # raw frames kept while working
            assert any(n.startswith(f"samples/{sid}/input/frames/") for n in names)
            assert f"samples/{sid}/result/all_in_focus.png" in names
            assert f"samples/{sid}/result/height_um.npy" in names
        assert not any(n.startswith("/") or ".." in n.split("/") for n in names)


def test_import_brings_back_the_same_samples_without_computing(client):
    wid = new_ws(client)
    for i in range(3):
        add(client, wid, 1100 + i, name=f"s{i}")
    before = wait_ws_done(client, wid)
    data = export(client, wid)
    client.delete(f"/api/workspaces/{wid}")  # the user finished and closed everything
    r = import_zip(client, data)
    assert r.status_code == 201
    new = r.json()["workspace_id"]
    assert new != wid
    ws = get_ws(client, new)  # right away, no waiting
    assert [s["name"] for s in ws["samples"]] == ["s0", "s1", "s2"]
    assert all(s["status"] == "done" for s in ws["samples"])
    for old_s, new_s in zip(before["samples"], ws["samples"]):
        a = client.get(f"/api/jobs/{new_s['job_id']}/files/height_um.npy").content
        b = zipfile.ZipFile(io.BytesIO(data)).read(f"samples/{old_s['sample_id']}/result/height_um.npy")
        assert a == b
    # and the user can keep adding
    add(client, new, 1103, name="s3")
    assert len(get_ws(client, new)["samples"]) == 4


def test_import_after_algorithm_change_runs_again(client):
    wid = new_ws(client)
    add(client, wid, 1200)
    wait_ws_done(client, wid)
    data = export(client, wid)
    client.delete(f"/api/workspaces/{wid}")
    junk = b"tampered"

    def change(name, b):
        if name == "workspace.json":
            head = json.loads(b)
            head["pipeline_version"] = "0-old"
            return json.dumps(head).encode()
        if name.endswith("result/height_um.npy"):
            return junk
        return b

    r = import_zip(client, rezip(data, change))
    assert r.status_code == 201
    ws = wait_ws_done(client, r.json()["workspace_id"])
    assert ws["samples"][0]["status"] == "done"
    got = client.get(f"/api/jobs/{ws['samples'][0]['job_id']}/files/height_um.npy").content
    assert got != junk  # computed again from the input frames, the zip's result was not used
    assert ws["samples"][0]["name"].startswith("sample1200")


def test_imported_results_are_never_reused_by_other_uploads(client):
    wid = new_ws(client)
    add(client, wid, 1300)
    wait_ws_done(client, wid)
    data = export(client, wid)
    client.delete(f"/api/workspaces/{wid}")
    junk = np.full((4, 4), 1e6, np.float32)
    buf = io.BytesIO()
    np.save(buf, junk)
    planted = rezip(data, lambda n, b: buf.getvalue() if n.endswith("result/height_um.npy") else b)
    assert import_zip(client, planted).status_code == 201
    # someone else uploads the same frames: the server computes its own result
    other = new_ws(client)
    job = add(client, other, 1300)["job_id"]
    wait_done(client, job)
    got = client.get(f"/api/jobs/{job}/files/height_um.npy").content
    assert got != buf.getvalue()


@pytest.mark.parametrize("case", ["garbage", "no_header", "wrong_format", "future_version", "dotdot", "absolute", "missing_input"])
def test_bad_import_is_refused_and_creates_nothing(client, case):
    wid = new_ws(client)
    add(client, wid, 1400)
    wait_ws_done(client, wid)
    data = export(client, wid)

    def head(fn):
        return rezip(data, lambda n, b: json.dumps(fn(json.loads(b))).encode() if n == "workspace.json" else b)

    if case == "garbage":
        bad = b"PK\x03\x04 not really"
    elif case == "no_header":
        bad = rezip(data, lambda n, b: None if n == "workspace.json" else b)
    elif case == "wrong_format":
        bad = head(lambda h: {**h, "format": "something-else"})
    elif case == "future_version":
        bad = head(lambda h: {**h, "version": 99})
    elif case == "missing_input":
        bad = rezip(data, lambda n, b: None if "/input/" in n else b)
    else:
        evil = "samples/x/../../../evil.txt" if case == "dotdot" else "/tmp/evil.txt"
        buf = io.BytesIO()
        with zipfile.ZipFile(io.BytesIO(data)) as src, zipfile.ZipFile(buf, "w") as dst:
            for info in src.infolist():
                dst.writestr(info.filename, src.read(info.filename))
            dst.writestr(evil, b"x")
        bad = buf.getvalue()
    n = ws_count()
    r = import_zip(client, bad)
    assert r.status_code == 400, r.text
    assert ws_count() == n
    assert not os.path.exists("/tmp/evil.txt") or case != "absolute"


def test_import_over_the_space_limit_is_refused(client, monkeypatch):
    from app import config
    wid = new_ws(client)
    add(client, wid, 1500)
    wait_ws_done(client, wid)
    data = export(client, wid)
    monkeypatch.setattr(config, "WORKSPACE_MAX_MB", 0.001)
    n = ws_count()
    assert import_zip(client, data).status_code == 413
    assert ws_count() == n


# ---------- files for the 3D viewer ----------

def test_s2_sample_has_a_height_grid_for_the_viewer(client):
    wid = new_ws(client)
    job = add(client, wid, 1600)["job_id"]
    s = wait_done(client, job)
    assert {"view.json", "height_grid.bin"} <= set(s["files"])
    view = client.get(f"/api/jobs/{job}/files/view.json").json()
    assert view["kind"] == "heightgrid" and view["dtype"] == "float16"
    assert view["data"] == "height_grid.bin" and view["image"] == "all_in_focus.png"
    assert view["pixel_um"] > 0
    raw = client.get(f"/api/jobs/{job}/files/height_grid.bin").content
    assert len(raw) == view["width"] * view["height"] * 2
    h = np.frombuffer(raw, "<f2")
    assert np.isfinite(h).all()
    assert view["z_min_um"] - 1e-2 <= h.min() and h.max() <= view["z_max_um"] + 1e-2


def test_s3_sample_has_packed_meshes_for_the_viewer(client):
    job = client.post("/api/examples/spheres_s3/run").json()["job_id"]
    s = wait_done(client, job)
    assert {"view.json", "model_view.bin", "model_view_lod.bin", "model.ply"} <= set(s["files"])
    view = client.get(f"/api/jobs/{job}/files/view.json").json()
    assert view["kind"] == "mesh" and view["dtype"] == "int16"
    assert view["data"] == "model_view.bin" and view["lod"] == "model_view_lod.bin"
    full = client.get(f"/api/jobs/{job}/files/model_view.bin").content
    lod = client.get(f"/api/jobs/{job}/files/model_view_lod.bin").content
    assert len(full) == view["vertices"] * 3 * 2 + view["triangles"] * 3 * 4
    assert 0 < len(lod) < len(full)
    ply = client.get(f"/api/jobs/{job}/files/model.ply").content
    assert len(full) < len(ply)  # packed is smaller than the PLY


def test_viewer_files_revalidate(client):
    wid = new_ws(client)
    job = add(client, wid, 1700)["job_id"]
    wait_done(client, job)
    r = client.get(f"/api/jobs/{job}/files/height_grid.bin")
    assert r.headers["cache-control"] == "no-cache"
    again = client.get(f"/api/jobs/{job}/files/height_grid.bin", headers={"If-None-Match": r.headers["etag"]})
    assert again.status_code == 304
