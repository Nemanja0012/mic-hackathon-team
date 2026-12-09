# Communication protocol

Goal: fast updates without waiting on git.

## Channels

| Tool | Use for | Speed |
|---|---|---|
| Team Slack channel (private, suggested name `mic-hack-team`) | Live updates, requests, merge requests | Seconds |
| Shared Google Sheet (task board) | One row per task: owner, state, blocked-by | Minutes |
| Shared Google Drive folder | Big files, datasets, drafts, screenshots | Not for chat |
| Git and PRs | Code and the written source of truth | Slow, durable |
| `STATUS.md` | Checkpoint snapshot | Every 2 hours |

Rule of thumb: chat for now, sheet for who-does-what, git for what ships.

## Message format

Start every message with a tag and your role:

`[TAG] role: message`

| Tag | Meaning |
|---|---|
| `DONE` | Something is finished and usable. Say where. |
| `NEED` | You need something from another role. Say what and by when. |
| `BLOCKED` | You cannot proceed. Say why. |
| `MERGE-REQ` | A PR is ready for a human to merge. Include the PR link. |
| `HOLD` | Do not merge this yet. Say why. |
| `DECISION` | A choice was made. Link to `docs/decisions/`. |
| `FYI` | Information, no action needed. |
| `DIGEST` | Checkpoint summary from the coordinator. |

Examples of the shape:

- `[NEED] frontend: backend, I need a sample response for the result endpoint by 15:00.`
- `[MERGE-REQ] reviewer-merger: PR for upload endpoint is approved, ready for a human.`

## Habits

- One topic per message, one or two lines.
- Use threads for discussion, keep the channel readable.
- Name the role you want to act: "backend:", "ml-data:".
- Confirm receipt of a `NEED` with a thumbs-up reaction, then reply when done.
- No secrets, tokens, or personal data in any channel.

## Merging

Merges are confirmed by humans. An agent may post `MERGE-REQ`, but only a human clicks merge and then posts `DONE: merged <PR>`.

## Checkpoints

Every 2 hours the coordinator posts a `DIGEST` and updates `STATUS.md`. Every role replies with one line if its row is outdated.
