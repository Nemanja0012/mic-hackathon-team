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


def frame_set_zip(kind="focus_stack", n=3, folder=True, wds=None):
    wds = wds if wds is not None else [5.0 + i * 0.002 for i in range(n)]
    n = len(wds)
    meta = {"kind": kind, "task": "S2-a", "seed": 3, "image_size": [256, 192],
            "frames": [{"file": f"frames/{i:03d}.png", "wd_mm": w} for i, w in enumerate(wds)]}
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
    assert r.headers["cache-control"] == "no-cache"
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
    assert s["status"] == "done" and s["mock"] is False and s["params"]["window_px"] == 21, s
    r3 = client.post("/api/jobs", data={"kind": "s2", "params": json.dumps({"window_px": 31, "smooth": False})},
                     files={"file": ("a.zip", z)})
    assert r3.json()["job_id"] != r1.json()["job_id"]
    s3 = wait_done(client, r3.json()["job_id"])
    assert s3["status"] == "done" and s3["params"]["window_px"] == 31 and s3["params"]["smooth"] is False


def test_s2_defaults_are_petars():
    """The web app defaults must stay Petar's tuned values (reconstruction.s2.PARAMS), under the same names."""
    from app.params import PARAMS
    from app import pipeline
    s2 = pipeline._import_reconstruction("s2")
    for name, spec in PARAMS["s2"].items():
        assert name in s2.PARAMS and spec["default"] == s2.PARAMS[name], name


def test_s2_any_frame_count_and_spacing(client):
    """Stacks differ per task (Petar: 5 to 22 frames, uneven after adaptive steps). All must reconstruct."""
    for wds in ([5.0], [5.0, 5.003], [5.0, 5.001, 5.004, 5.005, 5.009], [5.0 + i * 0.0039 for i in range(22)]):
        r = client.post("/api/jobs", data={"kind": "s2"}, files={"file": ("a.zip", frame_set_zip(wds=wds))})
        s = wait_done(client, r.json()["job_id"])
        assert s["status"] == "done" and s["mock"] is False, (len(wds), s)
        wd = np.load(io.BytesIO(client.get(f"/api/jobs/{s['job_id']}/files/focus_wd_mm.npy").content))
        assert np.abs(np.unique(wd)[:, None] - np.array(wds)[None]).min(1).max() < 1e-6   # only recorded distances
        lv = s["color_ranges"]["wd_levels"]
        assert [l["mm"] for l in lv] == sorted(round(w, 5) for w in wds)


def test_upload_zip_without_folder(client):
    r = client.post("/api/jobs", data={"kind": "s2", "detector": "both"}, files={"file": ("a.zip", frame_set_zip(folder=False))})
    assert r.status_code == 200
    assert wait_done(client, r.json()["job_id"])["detector"] == "both"


def challenge_export_zip(n=3, folder=False):
    """The challenge's own export (up2 sample sets): no kind, no frames[].file, image_px, "<i>_wd..." names."""
    meta = {"label": "S2-a_seed2", "task": "S2-a", "seed": 2, "image_px": [256, 192], "n_frames": n,
            "frames": [{"frame": i, "height_um": -i * 0.9, "wd_mm": 5.0 + i * 0.002} for i in range(n)]}
    buf, prefix = io.BytesIO(), ("set/" if folder else "")
    with zipfile.ZipFile(buf, "w") as zf:
        zf.writestr(prefix + "meta.json", json.dumps(meta))
        for i in range(n):
            b = io.BytesIO()
            Image.fromarray(np.full((192, 256), 100 + 20 * i, np.uint8)).save(b, "PNG")
            zf.writestr(prefix + f"{i:02d}_wd{5.0 + i * 0.002:.4f}mm.png", b.getvalue())
    return buf.getvalue()


def test_upload_challenge_export(client):
    for folder in (False, True):
        r = client.post("/api/jobs", data={"kind": "s2"}, files={"file": ("test.zip", challenge_export_zip(folder=folder))})
        assert r.status_code == 200, r.text
        s = wait_done(client, r.json()["job_id"])
        assert s["status"] == "done" and s["mock"] is False, s
    r = client.post("/api/jobs", data={"kind": "s3"}, files={"file": ("test.zip", challenge_export_zip())})
    assert r.status_code == 400 and "focus_stack" in r.text   # an S2 export is still refused on the S3 tab


def test_normalize_meta_keeps_interface_format():
    from app.pipeline import normalize_meta
    meta = {"kind": "focus_stack", "task": "S2-a", "image_size": [4, 4], "frames": [{"file": "frames/000.png", "wd_mm": 5.0}]}
    assert normalize_meta(meta, ["frames/000.png", "meta.json"]) == meta
    amb = {"task": "S2-a", "frames": [{"frame": 0, "wd_mm": 5.0}]}
    assert "file" not in normalize_meta(amb, ["00_a.png", "frames/00_b.png"])["frames"][0]   # ambiguous: no guess


def test_bad_requests(client):
    z = frame_set_zip()
    cases = [
        (dict(data={"kind": "s9"}, files={"file": ("a.zip", z)}), "kind must be"),
        (dict(data={"kind": "s2", "detector": "xx"}, files={"file": ("a.zip", z)}), "detector must be"),
        (dict(data={"kind": "s2", "params": "{"}, files={"file": ("a.zip", z)}), "not valid JSON"),
        (dict(data={"kind": "s2", "params": '{"nope": 1}'}, files={"file": ("a.zip", z)}), "unknown parameter"),
        (dict(data={"kind": "s2", "params": '{"window_px": 2}'}, files={"file": ("a.zip", z)}), "between"),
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
    assert r["detectors"] == ["il", "se", "both"] and "window_px" in r["params"]
    assert client.get("/api/params/zz").status_code == 404


def test_ply_roundtrip_and_decimation(tmp_path):
    V, F = mock.sphere_pile(count=6, n=48)
    p = str(tmp_path / "m.ply")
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


def test_colours():
    from app import maps
    # working distance levels: ordered, shortest distance (highest) red, longest blue, all distinct
    p = maps.palette(15).astype(int)
    assert p[0][0] > p[0][2] and p[-1][2] > p[-1][0] and len({tuple(c) for c in p}) == 15
    assert maps.palette(1).shape == (1, 3)
    # height preview: coloured over the same range the legend reports, flat parts barely darkened
    h = mock.height_map(256, 192, seed=1)
    lo, hi = maps.height_range(h)
    assert np.allclose([lo, hi], np.nanpercentile(h.astype(np.float64), [1, 99]))
    flat = maps.height_rgb(np.zeros((8, 8)) + 1.0, 0.0, 2.0)
    unshaded = maps.height_rgb(np.zeros((8, 8)) + 1.0, 0.0, 2.0, shade=False)
    assert np.all(np.abs(flat.astype(int) - unshaded.astype(int) * 0.92) <= 2)
    h[0, 0] = np.nan
    assert maps.height_rgb(h)[0, 0].tolist() == [0, 0, 0]


def test_example_uses_real_stack(client, tmp_path, monkeypatch):
    """With EXAMPLE_S2_DIR set to a frame folder, the S2 example runs the real code on it, and the folder is kept.
    Run in this process: the worker processes do not see a setting patched here."""
    from app import config, jobs, pipeline
    from app.params import validate_params
    zipfile.ZipFile(io.BytesIO(frame_set_zip(folder=False))).extractall(tmp_path)
    monkeypatch.setattr(config, "EXAMPLE_S2_DIR", str(tmp_path))
    job_id = jobs.make_id("test-example", str(tmp_path))
    jobs.create(job_id, "s2", "il", validate_params("s2", {}), {"type": "example", "name": "tin_balls_s2"})
    pipeline.run_job(job_id)
    s = jobs.read(job_id)
    assert s["status"] == "done" and s["mock"] is False, s
    assert (tmp_path / "meta.json").is_file() and (tmp_path / "frames").is_dir()


def test_previews_revalidate(client):
    """Previews are drawn by the server and change when the colours change: never cached as immutable."""
    r = client.post("/api/jobs", data={"kind": "s2"}, files={"file": ("a.zip", frame_set_zip(n=4))})
    job_id = wait_done(client, r.json()["job_id"])["job_id"]
    for url in (f"/api/jobs/{job_id}/wd_preview.png?colours=2", f"/api/jobs/{job_id}/files/height_preview.png?colours=2"):
        r = client.get(url)
        assert r.status_code == 200 and r.headers["cache-control"] == "no-cache", url
    assert client.get(f"/api/jobs/{job_id}/files/all_in_focus.png").headers["cache-control"] == "no-cache"


def test_cache_policy(client):
    """A reload always gets the latest: API JSON is never cached, files revalidate (304 when unchanged)."""
    for url in ("/api/health", "/api/jobs", "/api/examples", "/api/params/s2"):
        assert client.get(url).headers["cache-control"] == "no-store", url
    job_id = client.post("/api/examples/tin_balls_s2/run").json()["job_id"]
    wait_done(client, job_id)
    assert client.get(f"/api/jobs/{job_id}").headers["cache-control"] == "no-store"
    for name in ("all_in_focus.png", "height_preview.png"):
        r = client.get(f"/api/jobs/{job_id}/files/{name}")
        r304 = client.get(f"/api/jobs/{job_id}/files/{name}", headers={"If-None-Match": r.headers["etag"]})
        assert r304.status_code == 304 and not r304.content, name


def test_s2_settings_reach_solver(client):
    settings = dict(window_px=19, dog_sigma_px=1.5, smooth=False, subframe=False,
                    median=1, lam=10.5, sigma_i=40, ds=3)
    z = frame_set_zip()
    def submit(values):
        return client.post("/api/jobs", data={"kind": "s2", "params": json.dumps(values)},
                           files={"file": ("stack.zip", z)})
    for invalid in ({"dog_sigma_px": 0}, {"ds": 2.5}, {"smooth": "false"}, {"sigma_i": 0}):
        assert submit(invalid).status_code == 400
    job = wait_done(client, submit(settings).json()["job_id"])
    assert job["status"] == "done" and not job["mock"]
    assert job["params"] == settings
    path = "/api/jobs/" + job["job_id"] + "/files/height_um.npy"
    height = np.load(io.BytesIO(client.get(path).content))
    assert np.isfinite(height).all()
    assert np.allclose(height / 2, np.round(height / 2), atol=1e-5)
