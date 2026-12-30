# Peak Release Check

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://peak-release-check.demo.tanglement.ai)

A booking site releases all year, and a fault in a peak costs the most. This app checks a release
before it ships and helps decide afterwards whether it stays.

**Live demo: [peak-release-check.demo.tanglement.ai](https://peak-release-check.demo.tanglement.ai)**

All code, figures and peak dates are made up.

## Try it

Press **Guided tour**, or load the risky release, press **Check this release** and read each finding.

## What it checks

- **Django migrations:** dropped or renamed fields, new required columns, `AlterField`, indexes and constraints that block writes,
  concurrent indexes inside a transaction, data migrations with no way back.
- **Celery tasks:** a task removed or renamed, or a signature that messages already queued can no longer call.
- **Release time:** weekdays and working hours, and a narrow slot inside peak dates.
- **After release:** bookings every 10 minutes against the usual figures. Roll back needs a drop of 15% or more that is also
  three standard deviations of a Poisson count.

## Limits

The migration and task code is parsed with Python's `ast` module and never run. Table sizes are not known, so lock warnings
are cautions. It reads one migration at a time and only task functions written in the pasted text. Real booking counts vary
more than a Poisson count, so the thresholds would need tuning on real figures.

## Stack

Python 3.11, FastAPI and Vue 3 (served from this app; MIT licence, see `THIRD-PARTY.md`).

## Run it

```
pip install -e ".[dev]" && pytest -q
uvicorn releasecheck.api:app --port 8080
```
