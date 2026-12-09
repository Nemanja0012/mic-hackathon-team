# Project Context

Every agent reads this first. Keep it short and current. Owner: Coordinator.

## Event

- Microscopy hackathon, hybrid, with mentors. Challenge is released at the start of the event.
- Team coordination also runs through the organizers' Slack and Miro. Our own team channel is separate (see `protocol/COMMUNICATION.md`).

## Challenge (fill in when released)

- Problem statement: TBD
- Dataset(s) and where they live: TBD
- Evaluation / judging criteria: TBD
- Submission deliverables and deadline: TBD

## Our approach (fill in during the first hour)

- Core idea in 3 sentences: TBD
- Success metric: TBD
- Out of scope: TBD

## Architecture (fill in once agreed)

- Stack: TBD (language, framework, hosting)
- Data flow: TBD (input -> processing -> model -> output -> UI)
- Where each module lives: see ownership table below

## Ownership

| Area | Folder | Agent role | Human |
|---|---|---|---|
| Coordination, status, decisions | `docs/`, `STATUS.md` | coordinator | TBD |
| Review and merge | whole repo (review only) | reviewer-merger | TBD |
| Server side | `server/` | backend | TBD |
| Client side | `client/` | frontend | TBD |
| ML and data | `ml/`, `data/` | ml-data | TBD |
| Tests and integration | `tests/` | integration-qa | TBD |
| Infra, CI, deploy | `infra/`, `.github/workflows/` | devops | TBD |
| Docs, slides, demo | `docs/`, `presentation/` | docs-presentation | TBD |

## Conventions

- Branches: `<role>/<short-topic>`, for example `backend/upload-endpoint`.
- Commits: small, imperative, one logical change each.
- Units and naming: defined in `INTERFACES.md`. Do not invent your own.
- Language of code and docs: English.
- No secrets, tokens, or personal data in the repo, ever. Use `.env` files that are git-ignored and share them through a private channel.
