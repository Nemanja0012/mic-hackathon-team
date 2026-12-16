# 0005: Workspaces, export and import, and a fast 3D viewer

Date: 2026-12-16. Decided by: proposed by Nemanja, for the team to confirm when work starts.
Status: **proposed**. `INTERFACES.md` changes (new `/api/workspaces` routes, listed below). That needs the `DECISION` post and reviewer approval before the routes are merged.

Tests that must pass when this is built (written first, they fail until then):

- `server/tests/test_workspaces.py` (server API, pytest)
- `client/e2e/workspace.spec.js` (what the user sees and clicks, Playwright)

How to run them is in `client/e2e/README.md` and at the end of this note.

## Context

Today a user uploads one frame set, gets one job, and the job id lives in the URL. The 3D viewer (`client/src/viewer.js`) loads a PLY and redraws 60 times a second even when nobody touches it. People will upload many samples (16, then 2 more), open several tabs, and compare results. It has to stay smooth and must never show old data.

Rules from Nemanja:

1. Keep data while the user works. When they are done and close their tabs, everything is dropped and they start over.
2. Never show stale data. Ctrl+Shift+R always loads the latest.
3. No caching the user has to think about. It is automatic.
4. The user can export the whole workspace and upload it again later to carry on. That way the server only keeps data while someone is working.

## Decision

### 1. A workspace is one person's working session

- A **workspace** is a list of **samples**. A sample is one upload (S2 frame stack or S3 tilt series) and its results.
- It has a random id of at least 16 letters and digits, and its own link: `#/w/<workspace id>`. The link is the key. There are no user accounts (one shared team login), so anyone with the link can see it.
- Opening the site (`#/`) creates a new empty workspace and moves to its link.
- **The workspace page is the master view**: an upload area, then a grid of sample cards (small picture, name, kind, status, time).
- A sample opens at `#/w/<workspace id>/s/<sample id>`, in the same tab or a new one. Every tab with that workspace id works on the same workspace.
- **Adding samples later appends them.** Uploading samples 17 and 18 keeps the first 16.
- **Tabs stay in sync.** When one tab adds or removes a sample, the others in the same browser update straight away (`BroadcastChannel`). Each tab also refreshes the list from the server when it gets focus.

### 2. Where data lives

On the server:

```
data/
  workspaces/<workspace id>.json   list of samples, created, last ping
  jobs/<job id>/                   one folder per job: input/ (kept), result/, job.json
```

- The job id is still worked out from the upload and the settings. The same upload twice, even in two workspaces, is one job and is not computed again.
- **The raw frames are kept while any live workspace uses the job**, so a sample can be run again with other settings and can be exported. Today they are deleted after processing.
- Limits: `WORKSPACE_MAX_MB` per workspace (default 2048). The existing `MAX_UPLOAD_MB` per upload stays. Over the limit, the server answers 413 and the page says how much space is left.
- Jobs wait in line for the worker processes. Cards show "waiting", "processing" or "done".

In the browser:

- Only the tab's own memory. No `localStorage`, IndexedDB, Cache API or service worker for workspace data. The current "Recent" list in `localStorage` is removed.
- The grid shows plain images. Live 3D only runs on an open sample page or in Compare (at most 4 views).
- Each tab keeps at most 4 loaded models in memory and frees the oldest.

### 3. When data is dropped

- **Every open tab pings the server** when it opens and every 30 seconds after that.
- **A workspace with no ping for `WORKSPACE_GRACE_MIN` minutes is deleted** (default 120). The grace period means a laptop going to sleep or a lost connection does not wipe someone's work.
- **When a workspace is deleted, its jobs go with it**, unless another live workspace uses the same job. A job used by a live workspace is never deleted, however old it is. Jobs outside workspaces (the old single-job flow and examples) keep the `JOB_TTL_HOURS` rule.
- **Delete workspace** button: wipes it at once, after a confirm dialog.
- **The page warns before leaving** (the browser's "Leave site?" box) when there are samples that were added or changed since the last export.

### 4. Export and import

- **Export** downloads one zip with everything needed to carry on:

```
workspace.json                  {"format": "sem-workspace", "version": 1, "pipeline_version": "...", "samples": [...]}
samples/<sample id>/job.json    kind, detector, params, status, timings
samples/<sample id>/input/      meta.json and frames, as uploaded
samples/<sample id>/result/     every result file
```

- **Import** (on every workspace page, and on a deleted workspace's page) uploads that zip and makes a **new** workspace with the same samples, names and order.
  - If the zip's `pipeline_version` matches the server, the results are used as they are. Nothing is computed again, so the samples show "done" at once.
  - If our algorithm changed since the export, the samples are run again from their input frames. Old exports keep working.
  - Imported results are kept apart from computed ones (their job id is worked out from the zip's files, not only the input). A later upload of the same frames is computed by the server and never reuses results someone imported, so an edited zip cannot plant fake results for others.
- The server checks the zip: paths that leave the folder (`../`, absolute paths), unknown format or version, missing files and oversize zips are refused (400 or 413) and nothing is created.

### 5. Caching, for the 3D viewer too

- Page and files: `no-cache` with an ETag, as since PR #33. The browser asks the server every time and gets a tiny "unchanged" answer when nothing changed. Built page assets stay `immutable` (their names change on every build).
- Workspace JSON, ping and export: `no-store`.
- Ctrl+Shift+R reloads the page and drops the tab's memory. The workspace survives because its id is in the URL, and the list is read fresh from the server.

### 6. The 3D viewer

Phase order, each one testable on its own:

1. **Draw only when needed.** Redraw while the user rotates, pans or zooms, and while the motion settles. Idle viewers draw nothing. Viewers off screen or in hidden tabs stop. Model files are read off the main thread.
2. **S2 height map in 3D.** When an S2 job finishes, the server also writes `view.json` and `height_grid.bin` (16-bit floats, row major). The browser bends one flat grid on the graphics card using that data, and lays the all-in-focus image on it. Controls: height scale, colour (image, height colours, wireframe).
3. **S3 meshes.** When an S3 job finishes, the server also writes `view.json`, `model_view.bin` and `model_view_lod.bin` (positions packed into 16-bit integers, 32-bit triangle indices). The small one shows first, then the full one replaces it without moving the camera. `model.ply` for scoring does not change.
4. **Compare.** Tick 2 to 4 samples, press Compare. One renderer draws all views. Cameras are linked.
5. **Tools.** Height profile along a line, distance between two points.

Targets: 60 frames a second on a laptop's built-in graphics with 4 views open, first picture in about 1 s, no freeze while loading.

`view.json`:

```
height grid:  {"kind": "heightgrid", "width": int, "height": int, "dtype": "float16", "pixel_um": float,
               "z_min_um": float, "z_max_um": float, "data": "height_grid.bin", "image": "all_in_focus.png"}
mesh:         {"kind": "mesh", "vertices": int, "triangles": int, "dtype": "int16", "scale_um": [x, y, z],
               "offset_um": [x, y, z], "data": "model_view.bin", "lod": "model_view_lod.bin"}
```

### 7. API (adds to `INTERFACES.md` after the decision process)

| Method | Path | Body | Returns |
|---|---|---|---|
| POST | `/api/workspaces` | none | 201 `{"workspace_id": "str"}` |
| GET | `/api/workspaces/{wid}` | none | `{"workspace_id", "created", "bytes", "limit_bytes", "samples": [{"sample_id", "name", "kind", "job_id", "status", "added"}]}` |
| POST | `/api/workspaces/{wid}/samples` | multipart: `kind`, `file`, optional `name`, optional `params` (JSON) | 201 `{"sample_id", "job_id"}` |
| DELETE | `/api/workspaces/{wid}/samples/{sid}` | none | 204 |
| POST | `/api/workspaces/{wid}/samples/{sid}/rerun` | JSON `{"params": {...}}` | 201 `{"sample_id", "job_id"}`, a new sample next to the old one |
| POST | `/api/workspaces/{wid}/ping` | none | 204 |
| GET | `/api/workspaces/{wid}/export` | none | the zip |
| POST | `/api/workspaces/import` | multipart: `file` | 201 `{"workspace_id": "str"}` |
| DELETE | `/api/workspaces/{wid}` | none | 204 |

Unknown or malformed ids answer 404. Results are still read through `/api/jobs/{job_id}/...`.

Server code: a new `app/workspaces.py` with `cleanup(grace_minutes, now=None) -> int` (deletes workspaces with no ping for `grace_minutes`, and the jobs only they used; returns how many workspaces it deleted). Limits are read from `config` on every request, so tests can change them. `path(wid)` gives the workspace's JSON file, which has at least `created`, `last_ping` (ISO times) and `samples`. `jobs.cleanup` must skip jobs a live workspace uses.

### 8. Page hooks the browser tests rely on

`data-testid` names: `upload-input` (file input, multiple), `sample-card` (with `data-status` and `data-sample-id`), `sample-link`, `sample-select`, `sample-delete`, `sample-count`, `compare`, `compare-view`, `export`, `import-input`, `delete-workspace`, `workspace-gone`, `space-left`, `viewer`, `view-mode-image`, `view-mode-height`, `view-mode-wire`, `z-scale`, `back-to-workspace`. Error messages use `role="alert"`.

`window.__semStats = {framesDrawn, liveViewers, cachedModels}`, updated by the viewer. Tests use it to check that idle viewers draw nothing and that memory stays bounded.

## Consequences

- Server lane: `app/workspaces.py`, routes in `app/main.py`, keep inputs, cleanup rules, view files in `app/pipeline.py` and `app/mock.py`, config `WORKSPACE_GRACE_MIN` and `WORKSPACE_MAX_MB`.
- Client lane: workspace page, sample page, compare, viewer rewrite, export and import buttons, remove "Recent".
- Reconstruction lane: nothing changes. Outputs stay the same.
- `INTERFACES.md`: the table above is added after approval.
- The bench (`#/run`) is not part of this and keeps working as it does.

## Alternatives considered

- **Keep data for a fixed 72 hours.** Simple, but keeps data nobody uses and does not match rule 1. Export makes the short lifetime safe.
- **Store workspaces in the browser (IndexedDB).** Survives closing tabs, which is what rule 1 says not to do, and can go stale.
- **User accounts.** Too much for a hackathon. The link is enough.
- **Send height maps as meshes.** 10 to 20 times bigger than the height grid, and slower to draw.

## Running the tests

Server (from `server/`):

```bash
.venv/bin/python -m pytest tests/test_workspaces.py -q
```

Browser (first time, from `client/e2e/`):

```bash
npm install && npx playwright install chromium
```

```bash
npx playwright test
```
