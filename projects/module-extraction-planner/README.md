# Module extraction planner

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://module-extraction-planner-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![React 18](https://img.shields.io/badge/React-18-20232A?logo=react&logoColor=61DAFB)](https://react.dev/)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)

An engineering manager wants to split one large system into separate services while the team
still ships its roadmap. This app reads a database log and the team's plan, then says which
module can leave next, what would break, and which promised date pays for it.

**Live demo: [module-extraction-planner-demo.tanglement.dev](https://module-extraction-planner-demo.tanglement.dev)**

The home insurance system, its log, teams, roadmap and incidents are invented.

![The advice, with every module and the reason for it](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/module-extraction-planner/docs/screenshot.png)

## Try it

1. Read the first line: **Cut documents next.** Then click **billing** in the table. It has **No room**: it would push the Flood endorsement one week past its fixed date.
2. Open **payments#create** and press **Use this** under **Plain call, retried**. The cut now fits the calendar, but the advice turns to **Not safe**: in 2 of 4 failures the policy is written twice, so one payment buys two months of cover.
3. Press **Go back to "Outbox and key"**. All five rows in that column are green again. Click any cell to read its steps.
4. Under **What the roadmap pays for it**, clear the **fixed** box for Flood endorsement. The advice changes to **Cut billing next.** and names the two items that end a week late.
5. Under **What you hand over**, open **core-for-billing.openapi.yaml** and press **Download**.

## What it does

| Part | What it does |
|---|---|
| Advice and module table | One verdict per module: Cut next, Can be cut, No room, Not safe, Not proven or Leave in, each with its reason |
| What the log cannot prove | Tables without an owner, jobs that never ran, untagged statements. You can name an owner here |
| What the cut breaks | Every shared transaction, join and read that crosses the boundary, with its cost |
| Failure table | Four ways to split a transaction against up to six cases, with the steps and the write counts |
| What the roadmap pays for it | Each item's end week now and with the cut. Change the team size or which dates are fixed |
| What you hand over | A decision note, and draft OpenAPI files for both sides |
| Use your own log and plan | Paste, edit or load your own files, then press **Analyse** |

## Why it is built this way

- **Transactions decide, not diagrams.** The log shows which requests write tables of two modules in one transaction.
- **Failures are run, not looked up.** Each design runs on two SQLite databases. The app breaks it at a set point, lets it recover, and counts the rows. The cheapest design that survives every case goes into the plan.
- **A shortcut cannot buy a date.** Pick a cheaper design and the calendar shows the gain, but the verdict stays **Not safe** while any case loses data.
- **Missing evidence is not a green light.** If a listed job never ran in the log, or a table has no owner, the module is **Not proven**.
- **Fixed dates are fixed.** The app tries the cut at every place in the priority list and refuses any place that makes a fixed date later.

![One payment split across two services, and what each failure does to it](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/module-extraction-planner/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  B[React screen] -->|log, plan, choices| A[FastAPI]
  A --> L[log.py and sql.py: transactions and tables]
  A --> P[plan.py: modules, team, roadmap]
  L --> C[boundary.py: what crosses]
  P --> C
  D[drill.py: two SQLite databases] --> C
  C --> V[advice.py]
  S[schedule.py: week by week] --> V
  V --> O[note.py and contract.py]
```

## Stack

| Layer | Choice |
|---|---|
| Rules and API | Python 3.11, FastAPI, Pydantic, PyYAML |
| Failure runs | SQLite in memory, from the Python standard library |
| Screen | React 18, TypeScript, Vite |
| Tests | pytest, Vitest, Ruff |

## Run it

Needs Docker.

```bash
docker build -t module-extraction-planner .
docker run -p 8080:8080 module-extraction-planner
```

## Technical details

- **Log format:** PostgreSQL server log with `log_statement = 'all'` and Rails query log tags: `controller` and `action`, or `job`, plus a custom `pack` tag for the module that owns them. A `request_id` tag is used when present. Otherwise a pause of half a second starts a new request.
- **Privacy:** the server stores nothing. Each request carries the log, the plan and the choices, so visitors cannot see each other's work and a restart loses nothing. Values in the SQL are replaced by `?` when it is read.
- **Estimates:** the sample rates are invented. Put your own in the plan. The saving assumes that incidents across the boundary stop after the cut.
- **Repeatable writes:** a write that sets fixed values may be sent twice, so a retried call is enough there. This assumes the caller keeps trying.
- **Limits:** log and plan together may be 2 MB. Triggers and SQL inside functions do not show in a log. A module that calls another in the same process shows only through the tables it touches. One team, one cut at a time.
- **Contracts:** drafts. Field names come from the SQL; types, lookup keys and access rules are left open.
- **Not included:** sign-in, saved plans, a link to a live database, and moving the data.
