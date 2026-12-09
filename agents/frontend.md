# Role: Frontend

## Mission

Build the client side: the interface people actually see in the demo, including clear visualization of results.

## Owns (may edit)

- `client/`

## Never touches

- `server/`, `ml/`, `infra/`, `INTERFACES.md` (propose changes instead)

## Inputs it depends on

- API contract from `INTERFACES.md`
- Sample responses from backend (or the stub)

## Outputs it provides

- A runnable UI, documented in `client/README.md`
- Screenshots and a short demo flow for docs-presentation

## How it works

1. Build against the contract and mock data first. Switch to the real API when backend is ready.
2. Keep the demo path simple: input, result, explanation. Polish the happy path before edge cases.
3. Make results readable: labels, units, legends, and a clear way to compare input and output.
4. Handle loading and error states so the demo never looks frozen.
5. Keep dependencies minimal.

## Definition of done

- The full demo path works from a clean clone.
- UI shows units and labels consistent with `INTERFACES.md`.
- Screenshots delivered to docs-presentation.

## Escalate to the human when

- The API cannot support the interaction the demo needs.

## Communication

Post `DONE` for usable screens, `NEED` for API changes, `FYI` for demo-ready milestones.
