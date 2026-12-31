# Restore proof desk: would the backup bring the system back?

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://restore-proof-desk.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)](https://www.sqlite.org/)

Whoever runs a company's systems sees "backup succeeded" every morning. That does not
say the copy can bring anything back. This app loads a backup into an empty database, checks
what came back, and writes down the result.

**Live demo: [restore-proof-desk.demo.tanglement.ai](https://restore-proof-desk.demo.tanglement.ai)**

All systems, owners, records and earlier restore dates are made up.

![The first screen: pick a system, restore it and check](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/restore-proof-desk/docs/screenshot.png)

## Try it

1. With **Billing** chosen under **System**, press **Restore it and check**. It reads **not proven**: the backup file does not open, although its job reported success.
2. Press **Restore the last good older backup**. Billing can come back, but 34 hours of data are lost. The promise was 24.
3. Choose **Oil well output data** and press **Restore it and check**. The backup opens and both tables are there, but 974 rows are missing and the newest record is 168 hours old.
4. Press **Restore the last good older backup**. Six older backups are rejected too, and the good one costs 178 hours of data.
5. Read **Which systems have a proven restore?** and **One line to keep for an auditor**: both now show what you restored. **Reset sample data** starts over.

## What it does

| Part | What it does |
|---|---|
| System | Five made-up systems with owner, last backup and last proven restore |
| Restore it and check | Loads the newest SQL dump into an empty SQLite database and runs five checks |
| Restore the last good older backup | Goes back night by night until one passes, and states the hours and records lost |
| Which systems have a proven restore? | System, owner, last backup, last proven restore |
| One line to keep for an auditor | One dated sentence counting what was proven in this visit |

Two faults are put in on purpose: one Billing file is cut off, and seven nights of production
backups were read from a database copy that had stopped updating.

## Who runs it this way

- [AWS Backup restore testing](https://docs.aws.amazon.com/aws-backup/latest/devguide/restore-testing.html) restores on a schedule, records how long it took and offers a validation step for your own checks.
- Google's book on site reliability, chapter [Data Integrity](https://sre.google/sre-book/data-integrity/): "you only know that you can recover your recent state if you actually do so".
- SOC 2 criterion A1.3, [quoted in a public article](https://linfordco.com/blog/availability-soc-2-trust-service-principle/): "The entity tests recovery plan procedures supporting system recovery to meet its objectives."

The app models that practice. It uses none of those services and is not an audit.

## Why it is built this way

- **The numbers come from the running database, not from the dump.** Row counts and a SHA-256 per table are taken at backup time. A backup read from the wrong place cannot agree with itself.
- **A file that loads without error can still be cut off.** A dump ends with `COMMIT`. If the load leaves a transaction open, the check fails.
- **Recent is a separate question from whole.** The newest restored record must be no older than the promised hours. An old backup can be intact and still break the promise.
- **A later check never runs on a database that did not load.** It shows **Not run**, not a pass.
- **The older backup is found by restoring, not by date.** Each night is loaded and checked until one passes.

![A cut off backup, and what the older one costs](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/restore-proof-desk/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI: api.py]
  A --> S[sample.py: five systems, nine nightly dumps]
  S --> C[checks.py: restore and five checks]
  C --> D[(Empty SQLite database in memory)]
  A --> V[Each visitor's results, in memory]
```

## Stack

| Layer | Choice |
|---|---|
| Page | Plain HTML, CSS, JavaScript |
| Server | Python 3.11, FastAPI, Uvicorn |
| Data | SQLite from the Python standard library, SQL dumps made with `iterdump` |
| Tests | pytest, ruff |
| Container | Docker, `python:3.11-slim` |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/restore-proof-desk
python3 -m venv .venv
. .venv/bin/activate
pip install -e ".[dev]"
ruff check src tests
pytest -q
python -m restoreproof
```

Then open http://localhost:8080.

## Technical details

- **Privacy:** a random cookie keeps your results apart from others'. There is no upload and no access log.
- **Limits:** results live in memory for up to 500 visitors and are lost on restart. Sample databases are small, so restores are fast.
- **Data:** generated at start and renewed after a day. The newest backup is 10 hours before that moment.
- **Tests:** every check, both faults, older restore, separate visitors, reset.
- **Assumptions:** every table has an `id` and a `recorded_at` column, and the backup job can write counts and checksums.
- **Left out:** cloud cost, alerts, access, sign-in and a language model. None answers whether a restore works.
- **Main choice:** SQLite in one container. A separate database server was not used; it would add size without changing the checks.
- **At ten times the size:** restores move to a queued job with disposable database servers, and checksums are computed table by table in the database.
- **People's data:** this demo holds none. A real restore target holds production data, so it needs the same access control, location and deletion rules.
