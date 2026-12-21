# table-health-monitor-console

A web console for keeping an eye on data tables. Each table has monitors that learn what normal looks like, flag the days that fall outside it, show which segment moved, and let the person reviewing say whether the alert was expected. Every table and number is invented.

**Live:** https://table-health-monitor-console-demo.tanglement.ai

## Try this (about three minutes)

1. **Start on the list.** Four tables, eight monitors. Some show "to review", the rest are healthy. The weekend dip in the row counts is not flagged, because the monitor learned it.
2. **Open `orders.row_count`.** The shaded band is normal. One dot sits far below it. The right-hand panel says which region explains the drop (EU) and by how much.
3. **Decide.** Press **This is a real issue** or **This was expected**. Go back: the monitor's count of open alerts changed. Mark two as expected and the page suggests lowering sensitivity.
4. **Tune it.** Open `shipments.late_rate` and drag **Sensitivity**. The count of flagged days updates as you drag, before anything is saved. **Save sensitivity** keeps it.
5. **Components tab.** The same badge, sparkline, band chart and segment bars the screens use, on fixed sample data.

## What it shows

- **A feature owned end to end.** One screen goes from a SQL query on the back end to a chart a person can act on, with the review and tuning controls in between.
- **Reusable interface pieces.** `StatusBadge`, `Sparkline`, `BandChart`, `SegmentBars` and `SensitivitySlider` each take a few props and are reused across screens; colours and spacing live in CSS variables.
- **A feedback loop with the people who use it.** Reviewing an alert changes the monitor's status and feeds the sensitivity hint, so the product learns from the reviewer.

## Run it locally

```bash
cd projects/table-health-monitor-console
pip install -e ".[dev]"
(cd frontend && npm install && npm run build) && STATIC_DIR=frontend/dist PYTHONPATH=src uvicorn table_health.api:app --port 8080
pytest -q && ruff check src tests
```

## Technical details

- Backend: Python 3.11, FastAPI. Metrics are rows in an in-memory SQLite table `daily (tbl, name, day, segment, value)`; the monitor series is a `GROUP BY day` with `SUM` or `AVG` per metric. `GET /api/monitors`, `GET|PUT /api/monitors/{table}/{metric}` (`?sensitivity=` previews without saving), `GET /api/anomalies/{id}/root-cause`, `POST /api/anomalies/{id}/feedback`, `DELETE /api/feedback`, `GET /health`.
- Detection (`detect.py`): per-weekday median as the expected value, residuals scaled by median absolute deviation, flagged when the robust z-score passes a threshold between 6 (quiet) and 2 (noisy). A floor on the scale keeps a flat series from dividing by zero.
- Root cause: the same baseline per segment; each segment's share is its absolute deviation over the sum of all segments' deviations on that day.
- Frontend: React 18 and TypeScript (strict) built with Vite, no UI library; charts are plain SVG. Components in `frontend/src/components`.
- State (saved sensitivity, reviews) is kept in memory and reset by "Start over" or a restart.
- Container: multi-stage (node build, then python:3.11-slim), non-root, `$PORT`, `GET /health`, 128 MB.
- Tests (`tests/test_core.py`): planted incident found with few false alarms, weekend dip not flagged, sensitivity changes the flagged set, flat series, root-cause segment and shares, status flips after review, feedback hint, input validation, saved sensitivity, series equals the SQL aggregate.
