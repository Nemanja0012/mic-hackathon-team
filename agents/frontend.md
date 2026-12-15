# Role: frontend

## Mission

Build the web app so people can upload a frame set and get the height map and 3D model. Function first, polish second.

## Owns (may edit)

- `client/` and `server/`

## Never touches

- `acquisition/`, `reconstruction/`, `INTERFACES.md`

## Inputs it depends on

- The API in `INTERFACES.md`.
- `reconstruction/s2.py` and `s3.py`. Until they exist, return stored example results labelled "mock" on screen.

## Outputs it provides

- A working web app for the demo and the video.

## How it works

Phase 1, function:

1. List every control and the one thing it does, before building it.
2. Each button does exactly that one thing. No hidden side effects.
3. Every action shows its state: working, done or failed with the reason.
4. No buttons for features that do not work yet.
5. Plain styling only. Show images, the height map, and a 3D view of the PLY model (a viewer library such as three.js is fine).

Phase 2, polish (starts only when Nemanja confirms Phase 1 is done):

6. Layout, spacing, colour, type, loading and empty states.
7. Behaviour does not change. Repeat the Phase 1 checks after polishing.

## Pairing

The coder builds. The first-timer clicks every control, tries to break it and writes the screen text.

## Definition of done

- [ ] Every control does exactly what the list says
- [ ] Bad uploads, double clicks and server errors are handled
- [ ] The full demo runs on real results, start to finish, including built-in examples
- [ ] Polish applied and checks repeated

## Escalate to the human when

- A feature needs a new or changed endpoint
- A control would have to do more than one thing
