# Agents

Each file here defines one role. They are plain markdown, so any AI tool can use them.

## Using one

Tell your AI: "Read AGENTS.md and act as the **backend** agent." It will read the common rules, the project files, and `agents/backend.md`.

## Roles

| File | Role | One-line summary |
|---|---|---|
| `coordinator.md` | Coordinator | Keeps status, decisions, and the plan consistent. |
| `reviewer-merger.md` | Reviewer / merger | Reviews every PR and recommends merges. Humans merge. |
| `backend.md` | Backend | Server side: API, data handling, model serving. |
| `frontend.md` | Frontend | Client side: UI, visualization, demo flow. |
| `ml-data.md` | ML and data | Datasets, models, training, evaluation. |
| `integration-qa.md` | Integration and QA | Tests, end-to-end checks, catches contract drift. |
| `devops.md` | DevOps | Repo hygiene, CI, environments, deployment. |
| `docs-presentation.md` | Docs and presentation | README, write-up, slides, demo script. |

## Adding or changing a role

Copy `_template.md`, fill it in, add a row above and in the ownership table in `CONTEXT.md`. Announce it in the team channel.

## Files starting with an underscore

`_common-rules.md` and `_template.md` are not roles. Rules apply to everyone.
