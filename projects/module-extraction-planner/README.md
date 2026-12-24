# Module extraction planner

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://module-extraction-planner-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![React 18](https://img.shields.io/badge/React-18-20232A?logo=react&logoColor=61DAFB)](https://react.dev/)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)

An engineering manager splits one large system into services while the team ships its roadmap. This app reads a database log and the team's plan, then says which
module can leave next, what would break, and which promised date pays for it.

**Live demo: [module-extraction-planner-demo.tanglement.dev](https://module-extraction-planner-demo.tanglement.dev)**

The home insurance system, its log, teams, roadmap and incidents are invented.

![The advice, with every module and the reason for it](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/module-extraction-planner/docs/screenshot.png)

## Try it

1. Read the first line: **Cut documents next.** Then click **billing** in the table. It has **No room**: it would push the Flood endorsement one week past its fixed date.
2. Open **payments#create** and press **Use this** under **Plain call, retried**. The cut now fits the calendar, but the advice turns to **Not safe**: in 2 of 4 failures the policy is written twice, so one payment buys two months of cover.
3. Press the **Go back to** button in the red box. All five rows under **Outbox and key** are green.
4. Under **What the roadmap pays for it**, clear the **fixed** box for Flood endorsement. The advice changes to **Cut billing next.** and names the two items that end a week late.
5. Under **What you hand over**, open the **core-for-billing** file and press **Download**.

## What it does

| Part | What it does |
|---|---|
| Advice and module table | One verdict per module: Cut next, Can be cut, No room, Not safe, Not proven or Leave in |
| What the log cannot prove | Tables without an owner, jobs missing from the log, untagged statements. Name an owner here |
| What the cut breaks | Every shared transaction, join and read that crosses the boundary, with its cost |
| Failure table | Four ways to split a transaction against up to six cases, with the steps and the write counts |
| What the roadmap pays for it | Each item's end week now and with the cut. Change the team size or the fixed dates |
| What you hand over | A decision note, and draft OpenAPI files for both sides |
| Use your own log and plan | Paste, edit or load your own files, then press **Analyse** |

## Why it is built this way

- **Transactions decide, not diagrams.** The log shows which requests write tables of two modules in one transaction. It covers only that period.
- **Failures are run, not looked up.** Each design runs on two SQLite databases. The app breaks it, lets it recover, and counts the rows. The cheapest design that survives every case in the table goes into the plan. It tests the pattern, not your code.
- **A shortcut does not buy a date.** A cheaper design may fit the calendar, but the verdict stays **Not safe** while a case fails. Failures outside the table are not tried.
- **Missing evidence is not a green light.** If a listed job or the whole module is absent from the log, or a table has no owner, the module is **Not proven**. A rare request can still be missed.
- **Fixed dates are fixed.** The app tries the cut at each place in the priority list and refuses a place that makes a fixed date late, or later than it already is. It trusts your estimates.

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

- **Log format:** PostgreSQL server log with `log_statement = 'all'` and Rails query log tags: `controller` and `action`, or `job`, plus a custom `pack` tag for the owning module. `request_id` is used when present. Otherwise a pause of half a second starts a new request.
- **Privacy:** the server stores nothing. Each request carries the log, the plan and the choices. Your browser tab keeps them until you close it or reset. Values in the SQL are replaced by `?` when it is read.
- **Estimates:** rates are invented. The gain assumes that incidents across the boundary stop after the cut.
- **Repeatable writes:** a write that sets fixed values may be sent twice, so a call that is retried until it succeeds is enough.
- **Limits:** log and plan together may be 2 MB, the plan 100,000 characters. Triggers, SQL inside functions and calls that touch no table do not show in a log. One team, one cut at a time.
- **Contracts:** drafts. Field names come from the SQL; types, lookup keys and access rules stay open.
- **Not included:** sign-in, a link to a live database, moving the data.
