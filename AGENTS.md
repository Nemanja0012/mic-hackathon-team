# Agent entry point

This file is read automatically by many AI tools. If you are an AI agent working in this repo, follow these steps in order.

1. Read `agents/_common-rules.md`.
2. Read `CONTEXT.md`, `INTERFACES.md`, and `STATUS.md`.
3. If your human names a role, read that role's file in `agents/`. Right now the only defined role is `reviewer-merger`.
4. If no role is named, act as a contributor: follow the common rules, work on a branch, open a pull request. If you are unsure what to work on, ask your human before changing files.
5. Follow `protocol/COMMUNICATION.md` for status updates.

Core rules, repeated because they matter most:

- Never push to `main`. Work on a branch and open a pull request.
- Nemanja is the only person who merges. The reviewer-merger agent reviews and recommends.
- Do not change `INTERFACES.md` without the decision process described in it.
- Never commit secrets, personal data, or large data files.
- When unsure, ask your human instead of guessing.
