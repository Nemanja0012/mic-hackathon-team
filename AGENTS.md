# Agent entry point

This file is read automatically by many AI tools. If you are an AI agent working in this repo, follow these steps in order.

1. Read `agents/_common-rules.md`.
2. Read `CONTEXT.md`, `INTERFACES.md`, and `STATUS.md`.
3. Find your role. Your human will say something like "act as the backend agent". Read `agents/<role>.md` for that role (for example `agents/backend.md`).
4. If no role has been named, ask your human which one before changing any file. Until then, work read-only.
5. Follow `protocol/COMMUNICATION.md` for status updates.

Available roles: `coordinator`, `reviewer-merger`, `backend`, `frontend`, `ml-data`, `integration-qa`, `devops`, `docs-presentation`.

Core rules, repeated because they matter most:

- Stay inside your role's folders.
- Do not change `INTERFACES.md` without the decision process described in it.
- Never commit secrets or large data files.
- Recommend merges, never perform them. A human clicks merge.
- When unsure, ask your human instead of guessing.
