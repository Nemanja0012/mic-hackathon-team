# Interfaces

The contracts between modules. Agree on these in the first hour. This file prevents most integration pain.

**Rule:** changing anything here needs (1) a Slack `DECISION` post, (2) reviewer-merger approval, (3) a note in `docs/decisions/`. Never change an interface silently inside your own module.

## Data formats

| Item | Format | Fields / shape | Units | Owner |
|---|---|---|---|---|
| Input image | TBD (for example TIFF/PNG) | TBD | TBD (px, nm/px) | ml-data |
| Model output | TBD | TBD | TBD | ml-data |
| API request | TBD | TBD | TBD | backend |
| API response | TBD | TBD | TBD | backend |

## API endpoints (backend -> frontend)

| Method | Path | Purpose | Request | Response | Status |
|---|---|---|---|---|---|
| TBD | TBD | TBD | TBD | TBD | planned |

## File and folder layout for exchanged data

- Raw data: `data/raw/` (read-only, never edited)
- Processed data: `data/processed/`
- Model artifacts: `ml/artifacts/`
- Large files are not committed. Put them in the shared Drive folder and reference them by name here.

## Naming

- Files: `snake_case`
- JSON keys: `snake_case`
- Timestamps: ISO 8601, UTC
- Coordinates and axes: TBD (origin, axis order)

## Changelog

| Date | Change | Decided by | Link |
|---|---|---|---|
| | | | |
