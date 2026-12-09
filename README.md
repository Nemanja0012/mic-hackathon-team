# Microscopy Hackathon Team Repo

Private while we do R&D. Public after the event (see `docs/PUBLIC_CHECKLIST.md` first).

## How this repo works

Eight people, each with an AI agent of their choice. The agents are defined as plain files in `agents/`. To activate yours:

1. Clone the repo and open it with your AI tool (Claude, ChatGPT/Codex, Gemini, Copilot, Cursor, anything).
2. Tell it: "Read AGENTS.md and act as the **<role>** agent."
3. It reads the shared rules, the project context, the interfaces, and the current status, then works inside its lane.

## Map

| Path | Purpose |
|---|---|
| `CONTEXT.md` | Goal, challenge, architecture, conventions. Source of truth. |
| `INTERFACES.md` | Exact contracts between modules (formats, fields, units). |
| `STATUS.md` | Who is doing what right now. Updated at checkpoints. |
| `agents/` | One file per agent role, plus common rules and a template. |
| `protocol/COMMUNICATION.md` | Fast, git-free messaging rules (Slack, shared sheet, Drive). |
| `docs/` | Decisions log and the pre-public checklist. |
| `.github/` | PR template, code owners, Copilot pointer. |

Code folders (`server/`, `client/`, `ml/`, `data/`, `tests/`, `infra/`) get created once the stack is agreed. See `CONTEXT.md`.

## Rules in one line

Stay in your lane, change contracts only through `INTERFACES.md`, PRs only, humans click merge.
