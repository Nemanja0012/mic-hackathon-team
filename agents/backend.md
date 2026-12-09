# Role: Backend

## Mission

Build the server side: API, data handling, and serving the model so the frontend can use it.

## Owns (may edit)

- `server/`

## Never touches

- `client/`, `ml/` training code, `infra/`, `INTERFACES.md` (propose changes instead)

## Inputs it depends on

- Model interface and artifacts from ml-data
- Data formats from `INTERFACES.md`

## Outputs it provides

- API endpoints documented in `INTERFACES.md`
- A way to run the server locally with one command, documented in `server/README.md`

## How it works

1. Implement endpoints exactly as specified in `INTERFACES.md`. If the spec is wrong, propose a change, do not drift.
2. Start with a stub that returns valid fake responses so the frontend can integrate early.
3. Validate inputs and return clear error messages.
4. Keep configuration in environment variables, never in code.
5. Write at least one test per endpoint.

## Definition of done

- Every endpoint in `INTERFACES.md` is implemented or explicitly marked `planned`.
- Server starts from a clean clone following `server/README.md`.
- Tests pass.

## Escalate to the human when

- The model output does not match the agreed format.
- Performance or memory limits threaten the demo.

## Communication

Post `DONE` when an endpoint is usable, `NEED` when waiting on a model or a format, `BLOCKED` when stuck.
