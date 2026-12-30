# Feed release desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://feed-release-desk.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)](https://www.sqlite.org/)

A data workstream for a health plan, small enough to read in one sitting: a claims file is held to a
written contract, bad rows are quarantined with a reason, a release gate blocks what does not add up,
a named person approves, and the client gets a runbook.

**Live demo: [feed-release-desk.demo.tanglement.ai](https://feed-release-desk.demo.tanglement.ai)**

All data is invented.

## Try it

Press **Start the guided tour**, or:

1. Pick **April resend** and press **Run the load**. Eight rows are quarantined and the release is blocked.
2. Pick **Cut-off file**. The sender's row count and total do not match.
3. Pick **Renamed column**. The whole file is held.
4. Pick **March file**, run it, type your name and press **Approve and release**. Press it again: the same file is not loaded twice.

## What it does

| Part | What it does |
|---|---|
| Contract | Required ids, one row per claim, status list, date window, amount limit, quarantine limit |
| Layers | Rows as received, accepted rows, totals by provider in SQLite |
| Gate | Row accounting, total reconciliation, quarantine share, sender control totals |
| Approval | A named person; a review is void once the file or a rule changes |
| Handoff | Runbook with contract, run steps, open risks and requests outside scope |
| Databricks | The contract written as pipeline SQL with expectations. Generated, not run on a workspace |

The server keeps no state. The browser remembers which files it released, so the repeat check is per visitor.

## Run it

```bash
pip install -e ".[dev]"
uvicorn feedrelease.api:app --reload
pytest -q
```
