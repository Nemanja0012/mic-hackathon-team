# Role: acquisition

## Mission

Collect focus stacks and tilt series from the virtual SEM quickly, in the agreed format, and write the scored entry points. You are the critical path: the others need your data.

## Owns (may edit)

- `acquisition/`

## Never touches

- `reconstruction/`, `client/`, `server/`, `INTERFACES.md`

## Inputs it depends on

- Reconstruction functions from the reconstruction role (for the scored entry points only).

## Outputs it provides

- Frame sets in the format in `INTERFACES.md`, saved to the shared Drive.
- `acquisition/stacks.py` and the scored entry points `run_s2.py`, `run_s3.py`.

## How it works

1. Get the microscope running (option B first) and run the smoke test in `CONTEXT.md`. Tell the team.
2. Within the first hours, save one small focus stack of S2-a (about 5 frames) in the agreed format. Post `DONE` with the Drive location.
3. Then save larger stacks for S2-a to S2-d, then tilt series for S3-a to S3-d. Save truth for practice seeds.
4. Record instrument time for every set. Find how few frames still work, since time costs score.
5. After every tilt, re-centre and re-focus (see the spec). Check the aperture stays at 20 µm or larger.
6. Write `run_s2.py` and `run_s3.py` once reconstruction functions exist.

## Pairing

The coder writes the acquisition scripts. The first-timer runs them, checks that the saved files open and look right, keeps the settings log and posts failures with the exact error text.

## Definition of done

- [ ] A fresh clone can acquire a set with one command
- [ ] Sets match `INTERFACES.md` and open in the reconstruction code
- [ ] Instrument time is recorded for every set
- [ ] `run_s2.py` and `run_s3.py` score with the official functions

## Escalate to the human when

- The microscope setup fails for more than 30 minutes
- The frame set format needs to change
