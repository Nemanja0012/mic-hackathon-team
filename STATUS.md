# Status

Updated about every 2 hours and before any merge request. One line per person. Live chat goes in Slack.

| Human | Role | Current task | State | Blocked by / needs | Branch / PR |
|---|---|---|---|---|---|
| Nemanja | reviewer-merger | Merge kickoff PR, invite team | doing | | nemanja/hackathon-kickoff |
| Bojana | acquisition | S2 focus stack acquisition (stacks.py, run_s2.py) | done | | bojana/s2-focus-stack |
| Bojana | frontend | Client: start, settings and results screens, Phase 2 polish done | review | Real results need reconstruction code; params and "both" detector not used by server yet | bojana/client-first-version |
| Petar | reconstruction | S2 depth-from-focus estimator; first S2-a frame sets (step 2.79 um and 1.0 um) | doing | Frames are on the shared Drive, only metadata and previews are in git | petar/s2_reconstruction |
| Boris | bench / evaluation | Evaluation procedure: seed split, `python -m bench.eval`, ADR 0005 | done | | PR #46 (merged) |
| Boris | bench / evaluation | Exam mode: `solution.py` (hand-in) and `bench.eval --mode exam` on SEM twins through the organisers' `evaluate.py`, ADR 0006 | review | | boris/eval-exam |

State values: `todo`, `doing`, `review`, `blocked`, `done`.

Add your row when you start.

## Open decisions

- None.

## Merge queue (reviewer-merger maintains)

1. Empty.
