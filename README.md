# Microscopy Hackathon Team Repo

Private while we do R&D. Public after the event (see `docs/PUBLIC_CHECKLIST.md` first).

## How this repo works

Eight people, each with an AI agent of their choice. Agents are defined as plain files in `agents/`. So far only one role exists: **reviewer-merger**. Other roles will be decided once we have the dataset and a plan.

To use the repo:

1. Clone it and open it with your AI tool (Claude, ChatGPT/Codex, Gemini, Copilot, Cursor, anything).
2. Tell it: "Read AGENTS.md." Without a named role it works as a contributor.
3. It reads the shared rules, the project context, the interfaces, and the current status, then works on a branch and opens a pull request.

## Merge policy

Everyone works on branches. Nobody pushes to `main`. The reviewer-merger agent reviews every PR and tells Nemanja what is ready, what needs his decision, and what must change. Only Nemanja merges.

## Map

| Path | Purpose |
|---|---|
| `CONTEXT.md` | Goal, challenge, architecture, conventions. Source of truth. |
| `INTERFACES.md` | Exact contracts between modules (formats, fields, units). |
| `STATUS.md` | Who is doing what right now. Updated at checkpoints. |
| `agents/` | Agent role files (only reviewer-merger so far), common rules, template. |
| `protocol/COMMUNICATION.md` | Fast, git-free messaging rules (Slack, shared sheet, Drive). |
| `docs/` | Decisions log and the pre-public checklist. |
| `.github/` | PR template, code owners, Copilot pointer. |

Code folders (`server/`, `client/`, `ml/`, `data/`, `tests/`, `infra/`) get created once the stack is agreed. See `CONTEXT.md`.

## Rules in one line

Branches and PRs only, contracts change only through `INTERFACES.md`, Nemanja clicks merge.
