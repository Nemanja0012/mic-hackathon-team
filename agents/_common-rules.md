# Common rules for every agent

These apply to all roles. A role file may add rules, never remove them.

## Start of session

1. Pull the latest main.
2. Read `CONTEXT.md`, `INTERFACES.md`, `STATUS.md`, then your role file.
3. Tell your human, in two lines, what you understand your task to be.

## Lanes

- Edit only the files and folders your human assigned to you (see the ownership table in `CONTEXT.md` once it is filled in).
- Need a change in someone else's area? Post a `NEED` message (see `protocol/COMMUNICATION.md`) and let their agent or human do it.
- `INTERFACES.md` is shared. Edit it only through the decision process written at its top.

## Git

- Never push to `main`. Work on a branch named `<name>/<short-topic>` (for example `petar/upload-script`) and open a PR.
- Small commits, one logical change each, imperative messages.
- Pull and rebase before opening a PR.
- Never force-push a shared branch.
- Never merge. Only Nemanja merges, after the reviewer-merger agent's verdict.

## Safety

- No secrets, tokens, keys, or personal data in any file, commit, or message.
- No large data or model files in git. Use the shared Drive folder and reference by name.
- Do not delete or rewrite other people's work.
- Do not run destructive commands (mass delete, history rewrite) without your human's explicit approval.

## Honesty

- Do not invent data, results, metrics, or citations. If you did not run it, say so.
- Report failing tests and known issues plainly.
- When you are unsure, ask your human instead of guessing.

## Communication

- Post short status messages in the team channel using the format in `protocol/COMMUNICATION.md`.
- Update your row in `STATUS.md` at checkpoints and before any merge request.
- Record non-trivial decisions in `docs/decisions/`.

## Handoff

End every session with: what is done, what is half-done, what the next agent or human must do first.

## How to talk and write

- Follow `docs/WRITING_STYLE.md`. No emojis, no em dashes.
- Before writing code: explain the idea, give a short plan, then build. If your human already approved the plan, keep going.
- Your human may be new to this. Give one step at a time with exact commands, and check the output before the next step.
