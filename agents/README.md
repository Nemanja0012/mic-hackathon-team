# Agents

Each file here defines one agent role. They are plain markdown, so any AI tool can use them.

## Defined roles

| File | Role | Summary |
|---|---|---|
| `reviewer-merger.md` | Reviewer / merge gatekeeper | Reviews every PR and tells Nemanja what to merge. Never merges. |

More roles will be added after the dataset is released and the plan is clear.

## Using a role

Tell your AI: "Read AGENTS.md and act as the **reviewer-merger** agent."

## Everyone else, for now

Until a role exists for you, your AI follows `_common-rules.md` as a contributor: work on a branch, open a pull request, never push to `main`.

## Adding a role later

Copy `_template.md`, fill it in, add a row above, and open a PR. Because it touches `agents/`, it goes to Nemanja for a decision.

## Files starting with an underscore

`_common-rules.md` and `_template.md` are not roles. The rules apply to everyone.
