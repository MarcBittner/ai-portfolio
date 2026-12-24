# Replication Release Rehearsal

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://replication-release-rehearsal-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![PostgreSQL](https://img.shields.io/badge/PostgreSQL-4169E1?logo=postgresql&logoColor=white)](https://www.postgresql.org/)

An application release can break the reporting database while the AWS DMS task still says that
replication is running. This app runs the release on real copies of both databases, compares each
row, and writes the runbook that keeps the reports right.

**Live demo: [replication-release-rehearsal-demo.tanglement.dev](https://replication-release-rehearsal-demo.tanglement.dev)**

The office, its cases and its people are invented.

![A release on the left, and beside each line what it does to the reporting database](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/replication-release-rehearsal/docs/screenshot.png)

## Try it

1. Press **Rehearse the release**. The task shows 1 table in error. The comparison finds 5 problems, and 2 of the 3 reports are wrong.
2. Read the finding beside each line of SQL. `back_wages` stopped because a view uses the changed column. `payment_plans` never arrives, because no mapping rule selects it.
3. Press **Use the first fix for all 6**, then **Rehearse again**. Each row and each report match. **Download the runbook** gives the steps and the tested files.
4. Press **It went in last night**, then **Find what is wrong**. On `case_notes.body`, press **Raise LobMaxSize only** and rehearse again. New notes arrive whole, but 2 old ones stay cut. They need a reload.
5. Press **Write your own** and try any release on the same tables.

## What it does

| Part | What it does |
|---|---|
| The release | Shows beside each statement what reaches the reporting database, with rows from both sides |
| The reports | Runs each report's own query on both databases |
| Your plan | Holds the table mappings, task settings and SQL files, which you can edit or let a fix change |
| Runbook | Puts the work in order, with the AWS CLI commands |

## Why it is built this way

- **The databases are real.** Each rehearsal gets its own copies of two PostgreSQL databases. Changes are read from the real change log with `test_decoding`, a plugin that DMS also uses.
- **The replication task is a stand-in.** No AWS account is behind it. `replicator.py` follows the published DMS rules for mappings, long text, table changes and errors. Where the guide is silent, such as defaults on new columns, it copies only what the log contains. Test the plan once on a real task.
- **Status is not proof.** The verdict comes from comparing rows, not from the task's table list. DMS has a data validation of its own. It is off in the sample and is not rehearsed.
- **A fix is a change to a file.** The download opens only for the files that passed the last rehearsal.
- **Repair is not the same as prevention.** After the release, a new setting helps new rows only. The app says which tables need a reload, and which report is empty while it runs.

![After the release: a higher limit does not repair the two notes that were cut before it](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/replication-release-rehearsal/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  B[Browser: release, mappings, settings] --> A[FastAPI]
  A -->|runs the release and a morning's work| S[(Source copy)]
  S -->|change log| R[replicator.py]
  R --> T[(Reporting copy)]
  S --> C[run.py: compare rows and reports]
  T --> C
  C --> F[plan.py: fixes and runbook]
  F --> B
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11, FastAPI, Pydantic |
| Databases | PostgreSQL with logical decoding, psycopg |
| Page | JavaScript modules and CSS, no build step |
| Tests | pytest against a real PostgreSQL server |

## Run it

```bash
docker build -t rehearsal .
docker run --rm -p 8080:8080 rehearsal
```

Then open port 8080 in a browser. The container has its own PostgreSQL. For the tests:

```bash
docker run -d -p 5432:5432 -e POSTGRES_PASSWORD=postgres postgres:17 -c wal_level=logical
pip install -e ".[dev]"
DATABASE_URL=postgres://postgres:postgres@localhost:5432/postgres pytest
```

## Technical details

- **Table changes:** an event trigger writes each change into `awsdms_ddl_audit`, as DMS does on PostgreSQL, because the log does not hold them.
- **Order of work:** settings, SQL before, release, changes, reloads, SQL after. If the release is already in, the fixes come after it. The runbook also has the way back.
- **Your SQL:** a reader lets through table, index and row statements and a list of plain functions. They run as a role without rights on the server, for up to 4 seconds each.
- **Limits:** one rehearsal runs at a time and the next ones wait. Two copies together may take 30 MB. A release has up to 30 statements.
- **Mappings:** selection rules and `remove-column`. Other rules are refused by name. Task settings that the rehearsal does not read are listed on the page.
- **Nothing is kept:** the copies are dropped after each run. Your files stay in the browser tab.
- **Not included:** Oracle or SQL Server sources, partitioned tables, long text in tables without a primary key, throughput and latency, Lambda and SNS jobs, and changes to a real task.
