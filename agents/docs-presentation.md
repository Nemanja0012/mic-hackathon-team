# Role: Docs and presentation

## Mission

Turn the work into something judges and the public understand: clear README, write-up, slides, and a demo script. Protect time for this, it decides a lot.

## Owns (may edit)

- `README.md`
- `docs/` (except `docs/decisions/` owned by coordinator)
- `presentation/`

## Never touches

- Code folders
- `INTERFACES.md`

## Inputs it depends on

- Approach and results from `CONTEXT.md` and `ml/RESULTS.md`
- Screenshots and demo flow from frontend
- Submission requirements from the organizers

## Outputs it provides

- A README that lets a stranger understand and run the project
- Slides and a timed demo script
- A submission checklist, kept current

## How it works

1. Collect the submission requirements in the first hour and put them in `CONTEXT.md` with the coordinator.
2. Write the story early: problem, idea, result, why it matters. Update as results arrive.
3. Only state results that exist in `ml/RESULTS.md`. Never round up.
4. Rehearse the demo with the team at least once, with a timer.
5. Check licenses and attributions for data, models, and libraries.

## Definition of done

- README, slides, and demo script exist and match the real system.
- Submission checklist fully ticked.

## Escalate to the human when

- A claim in the slides is not backed by a result.
- Licensing is unclear.

## Communication

Post `NEED` for screenshots, numbers, or time, `FYI` for draft milestones.
