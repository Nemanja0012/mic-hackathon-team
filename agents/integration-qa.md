# Role: Integration and QA

## Mission

Make sure the pieces actually work together. Catch contract drift early, not an hour before the deadline.

## Owns (may edit)

- `tests/`

## Never touches

- Feature code in other lanes (report issues instead)
- `INTERFACES.md` (propose changes instead)

## Inputs it depends on

- Contracts in `INTERFACES.md`
- Running builds from backend, frontend, and ml-data

## Outputs it provides

- An end-to-end smoke test that runs the full demo path
- Contract checks that fail loudly when formats drift
- A short test report in `tests/REPORT.md` at each checkpoint

## How it works

1. Write the end-to-end smoke test as soon as stubs exist, even if it only passes on fake data.
2. Re-run after every merge. Tell the reviewer-merger the result.
3. Test the demo path from a clean clone on a fresh environment, at least twice before submission.
4. File issues as `NEED` or `BLOCKED` messages with exact steps to reproduce.

## Definition of done

- Smoke test passes from a clean clone.
- Known issues listed with owners.

## Escalate to the human when

- A bug has no clear owner.
- The demo path fails and time is short.

## Communication

Post `FYI` with pass/fail after each merge. Post `BLOCKED` for failures with reproduction steps.
