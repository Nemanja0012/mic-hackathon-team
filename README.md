# Microscopy Hackathon Team Repo

Private while we do R&D. Public after the event (see `docs/PUBLIC_CHECKLIST.md` first).

## How this repo works

Seven people, each with an AI agent of their choice. Roles are plain files in agents/. New here? Read docs/START_HERE.md.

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
| `docs/` | Decisions log, the pre-public checklist, and `docs/TEAM_SERVER.md` for the shared server. |
| `infra/` | Infrastructure scripts (the team server). |
| `.github/` | PR template, code owners, Copilot pointer. |

Code folders: acquisition/, reconstruction/, client/, server/. Create yours when you first need it.

## Rules in one line

Branches and PRs only, contracts change only through `INTERFACES.md`, Nemanja clicks merge.
