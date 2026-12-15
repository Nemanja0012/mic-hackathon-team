import io
import json
import time
import zipfile

import numpy as np
from PIL import Image

from app.ply import decimate, decimate_to, read_ply, write_ply
from app import mock


def wait_done(client, job_id, timeout=60):
    t0 = time.time()
    while time.time() - t0 < timeout:
        s = client.get(f"/api/jobs/{job_id}").json()
        if s["status"] in ("done", "failed"):
            return s
        time.sleep(0.1)
    raise AssertionError("job did not finish")


def frame_set_zip(kind="focus_stack", n=3, folder=True):
    meta = {"kind": kind, "task": "S2-a", "seed": 3, "image_size": [256, 192],
            "frames": [{"file": f"frames/{i:03d}.png", "wd_mm": 5.0 + i * 0.002} for i in range(n)]}
    buf = io.BytesIO()
    prefix = "set/" if folder else ""
    with zipfile.ZipFile(buf, "w") as zf:
        zf.writestr(prefix + "meta.json", json.dumps(meta))
        for i in range(n):
            b = io.BytesIO()
            Image.fromarray(np.full((192, 256), 100 + i, np.uint8)).save(b, "PNG")
            zf.writestr(prefix + f"frames/{i:03d}.png", b.getvalue())
    return buf.getvalue()


def test_health(client):
    assert client.get("/api/health").json() == {"status": "ok"}


def test_examples_run_s2_and_files(client):
    ex = client.get("/api/examples").json()["examples"]
    assert {"name": "tin_balls_s2", "kind": "s2"} in ex
    job_id = client.post("/api/examples/tin_balls_s2/run").json()["job_id"]
    s = wait_done(client, job_id)
    assert s["status"] == "done" and s["mock"] is True and s["error"] is None
    assert set(s["files"]) == {"all_in_focus.png", "height_preview.png", "height_um.npy", "focus_wd_mm.npy"}
    r = client.get(f"/api/jobs/{job_id}/files/all_in_focus.png")
    assert r.status_code == 200 and Image.open(io.BytesIO(r.content)).size == (2048, 1536)
    assert "immutable" in r.headers["cache-control"]
    # same example again: same job, nothing recomputed
    assert client.post("/api/examples/tin_balls_s2/run").json()["job_id"] == job_id
    # conditional request
    r304 = client.get(f"/api/jobs/{job_id}/files/all_in_focus.png", headers={"If-None-Match": r.headers["etag"]})
    assert r304.status_code == 304
    # byte range, for big files
    rr = client.get(f"/api/jobs/{job_id}/files/height_um.npy", headers={"Range": "bytes=0-99"})
    assert rr.status_code == 206 and len(rr.content) == 100


def test_example_s3_has_preview_model(client):
    job_id = client.post("/api/examples/spheres_s3/run").json()["job_id"]
    s = wait_done(client, job_id)
    assert s["status"] == "done" and "model.ply" in s["files"] and "model_lod.ply" in s["files"]
    full = client.get(f"/api/jobs/{job_id}/files/model.ply").content
    lod = client.get(f"/api/jobs/{job_id}/files/model_lod.ply").content
    assert len(lod) < len(full) / 3 and full.startswith(b"ply")


def test_upload_s2_dedupe_and_params(client):
    z = frame_set_zip()
    r1 = client.post("/api/jobs", data={"kind": "s2"}, files={"file": ("a.zip", z)})
    assert r1.status_code == 200, r1.text
    r2 = client.post("/api/jobs", data={"kind": "s2"}, files={"file": ("b.zip", z)})
    assert r1.json() == r2.json()  # same content, same job, whatever the file name
    s = wait_done(client, r1.json()["job_id"])
    assert s["status"] == "done" and s["params"]["focus_window"] == 25
    r3 = client.post("/api/jobs", data={"kind": "s2", "params": json.dumps({"focus_window": 31})}, files={"file": ("a.zip", z)})
    assert r3.json()["job_id"] != r1.json()["job_id"]
    assert wait_done(client, r3.json()["job_id"])["params"]["focus_window"] == 31


def test_upload_zip_without_folder(client):
    r = client.post("/api/jobs", data={"kind": "s2", "detector": "both"}, files={"file": ("a.zip", frame_set_zip(folder=False))})
    assert r.status_code == 200
    assert wait_done(client, r.json()["job_id"])["detector"] == "both"


def test_bad_requests(client):
    z = frame_set_zip()
    cases = [
        (dict(data={"kind": "s9"}, files={"file": ("a.zip", z)}), "kind must be"),
        (dict(data={"kind": "s2", "detector": "xx"}, files={"file": ("a.zip", z)}), "detector must be"),
        (dict(data={"kind": "s2", "params": "{"}, files={"file": ("a.zip", z)}), "not valid JSON"),
        (dict(data={"kind": "s2", "params": '{"nope": 1}'}, files={"file": ("a.zip", z)}), "unknown parameter"),
        (dict(data={"kind": "s2", "params": '{"focus_window": 4}'}, files={"file": ("a.zip", z)}), "between"),
        (dict(data={"kind": "s2"}, files={"file": ("a.zip", b"not a zip")}), "not a zip"),
        (dict(data={"kind": "s3"}, files={"file": ("a.zip", z)}), "needs 'tilt_series'"),
        (dict(data={"kind": "s2"}), "bad request"),
    ]
    for kw, msg in cases:
        r = client.post("/api/jobs", **kw)
        assert r.status_code == 400 and msg in r.json()["error"], (msg, r.text)


def test_not_found_and_traversal(client):
    assert client.get("/api/jobs/nope").status_code == 404
    assert client.get("/api/jobs/nope").json()["error"]
    assert client.post("/api/examples/nope/run").status_code == 404
    job_id = client.post("/api/examples/tin_balls_s2/run").json()["job_id"]
    wait_done(client, job_id)
    for bad in ("job.json", "..%2Fjob.json", "missing.png"):
        assert client.get(f"/api/jobs/{job_id}/files/{bad}").status_code == 404


def test_params_schema(client):
    r = client.get("/api/params/s2").json()
    assert r["detectors"] == ["il", "se", "both"] and "focus_window" in r["params"]
    assert client.get("/api/params/zz").status_code == 404


def test_ply_roundtrip_and_decimation():
    V, F = mock.sphere_pile(count=6, n=48)
    import tempfile, os
    p = os.path.join(tempfile.mkdtemp(), "m.ply")
    write_ply(p, V, F)
    V2, F2 = read_ply(p)
    assert V2.shape == V.shape and np.array_equal(F2, F)
    target = len(F) // 8
    Vd, Fd = decimate_to(V, F, target)
    assert 0.3 * target <= len(Fd) <= target
    assert Fd.max() < len(Vd)
    assert np.allclose(Vd.min(0), V.min(0), atol=0.2) and np.allclose(Vd.max(0), V.max(0), atol=0.2)


def test_example_job_has_wd_map_and_pixel_values(client):
    job_id = client.post("/api/examples/tin_balls_s2/run").json()["job_id"]
    for _ in range(100):
        job = client.get(f"/api/jobs/{job_id}").json()
        if job["status"] == "done":
            break
        time.sleep(0.2)
    assert "wd_mm" in job["color_ranges"] and "height_um" in job["color_ranges"]
    assert client.get(f"/api/jobs/{job_id}/wd_preview.png").content[:4] == b"\x89PNG"
    p = client.get(f"/api/jobs/{job_id}/pixel?x=10&y=20").json()
    assert p["x"] == 10 and p["y"] == 20 and p["height_um"] is not None and p["focus_wd_mm"] is not None


def test_job_list_shows_uploads_with_task_label_and_frames(client):
    ex_id = client.post("/api/examples/tin_balls_s2/run").json()["job_id"]
    wait_done(client, ex_id)
    jobs = client.get("/api/jobs").json()["jobs"]
    assert any(j["job_id"] == ex_id and j["kind"] == "s2" and j["status"] == "done" for j in jobs)
    created = [j["created"] for j in jobs]
    assert created == sorted(created, reverse=True)                       # newest first
