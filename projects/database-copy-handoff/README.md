# Database Copy Handoff

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://database-copy-handoff.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A lender's test environment needs a fresh copy of the loan database. A restore that "worked" can
still overwrite the wrong one, or leave a test system that writes to real borrowers. This page
checks the request before the copy, checks the copy after it, and holds the handoff until it is safe.

**Live demo: [database-copy-handoff.demo.tanglement.ai](https://database-copy-handoff.demo.tanglement.ai)**

All names, servers, tickets and records are made up.

![The checks on the copy before it is handed over](docs/screenshot.png)

## Try it

Press **Guided tour**. Or by hand: set **Into** to **UAT**, close the sessions, back up the target,
press **Run the copy**, then apply each fix.

## What it does

| Part | What it does |
|---|---|
| Checks before | Direction, change ticket, window, SQL Server version, disk space, open sessions, backup of the target |
| The copy | One in-memory SQLite database is copied into another |
| Checks after | Row counts, users without a login, settings pointing at Production, live jobs, unsent messages, unmasked borrowers |
| Ticket update | Written from the checks and the fixes that ran, with the team to ask for each open one |
| Own settings | Finds production references in pasted name=value lines and removes credentials |

## Limits

- SQLite stands in for SQL Server. The T-SQL and PowerShell shown are written for SQL Server and have not been run on one.
- Server facts (versions, disk, sessions, jobs) are invented values, not read from a server.

## Run

```sh
pip install -e ".[dev]" && pytest -q
uvicorn copydesk.main:app --port 8080
```
