# Agents

Each file here defines one role. They are plain markdown, so any AI tool can use them.

| File | Role | Summary |
|---|---|---|
| `acquisition.md` | Data collection | Drives the virtual SEM, saves frame sets |
| `reconstruction.md` | Reconstruction | Height map and 3D model |
| `frontend.md` | Web app | Upload, results, 3D view. Function first |
| `reviewer-merger.md` | Review gate | Reviews every PR, never merges |

To use a role, tell your AI: "Read AGENTS.md and act as the acquisition agent. My name is NAME."

`_common-rules.md` applies to everyone. `_template.md` is for new roles.
