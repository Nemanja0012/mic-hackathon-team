# Status

Updated about every 2 hours and before any merge request. One line per person. Live chat goes in Slack.

| Human | Role | Current task | State | Blocked by / needs | Branch / PR |
|---|---|---|---|---|---|
| Nemanja | reviewer-merger | Merge kickoff PR, invite team | doing | | nemanja/hackathon-kickoff |
| Bojana | acquisition | S2 focus stack acquisition (stacks.py, run_s2.py) | done | | bojana/s2-focus-stack |
| Bojana | frontend | Client: start, settings and results screens, Phase 2 polish done | review | Real results need reconstruction code; params and "both" detector not used by server yet | bojana/client-first-version |
| Petar | reconstruction | S2 tin balls: ball model + stigmator from images (reconstruction/s2_ball); S2-b held-out check pending | review | Merge PR; S2-b seeds 5-8 and a live twin run still to score | petar/s2-ball-model |
| Boris | bench / evaluation | Evaluation procedure: seed split, `python -m bench.eval`, ADR 0005 | done | | PR #46 (merged) |
| Boris | bench / evaluation | Exam mode: `solution.py` (hand-in) and `bench.eval --mode exam` on SEM twins through the organisers' `evaluate.py`, ADR 0006 | review | | boris/eval-exam |
| Liza | S2 reconstruction | DiameterJ and MorphoLibJ substrate correction for S2-c and S2-d | review | Reviewer and merge | liza/s2-diameterj-morphoj |

State values: `todo`, `doing`, `review`, `blocked`, `done`.

Add your row when you start.

## Open decisions

- None.

## Merge queue (reviewer-merger maintains)

1. Empty.
