# Browser tests

**This branch (`nemanja/workspaces-plan`) is a reference and is never merged.** It holds the plan and the tests.
Build the feature on your own branch, and copy the tests and the plan into it with (from the repo root):

```bash
git fetch origin && git checkout origin/nemanja/workspaces-plan -- client/e2e server/tests/test_workspaces.py docs/decisions/0005-workspaces-and-3d-viewer.md
```

Run the same command again later to pick up updated tests. Your PR then carries the tests together with the code
that makes them pass.

These click through the web app like a user: workspaces, 16 then 2 more samples, tabs, export and import, and the
3D viewer. They follow `docs/decisions/0005-workspaces-and-3d-viewer.md` and fail until that is built.

They build the client, start the server on port 8765 with an empty temporary data folder, and run in Chromium.
They need `server/.venv` (with the server requirements) and Node.

First time, from this folder:

```bash
npm install && npx playwright install chromium
```

Run all:

```bash
npx playwright test
```

Run one by name:

```bash
npx playwright test -g "export, delete"
```

The server tests for the same feature:

```bash
cd ../../server && .venv/bin/python -m pytest tests/test_workspaces.py -q
```
