# Rollback Path Planner

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://rollback-path-planner-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![React 18](https://img.shields.io/badge/React-18-20232A?logo=react&logoColor=61DAFB)](https://react.dev/)

A release breaks production and someone has to choose: roll back, switch a feature off, or fix it forward. A rushed
rollback can cause a second outage, because the old code meets a database that has already changed. This app rehearses
each way out on the files of the release and shows what would break, before anyone touches production.

**Live demo: [rollback-path-planner-demo.tanglement.dev](https://rollback-path-planner-demo.tanglement.dev)**

The release, services and numbers are invented. Nothing here touches a real cloud.

![The planner advising against an immediate rollback, with the failures it would cause](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/rollback-path-planner/docs/screenshot.png)

## Try it

1. The first screen reads **Do not press rollback yet. Repair first, then roll back: 11 min.** Below it, **Press rollback** is rehearsed: Argo CD refuses, two API queries fail with MySQL errors 1364 and 1054, and 10% of app calls lose their route.
2. Press **Show the safe steps**. Eight steps, none of which breaks anything, with the repair SQL in the fourth.
3. Untick **Repair the database so both releases can use it**. The rehearsal runs again and the errors come back. Tick it again and press **Download runbook** for a shell script that waits before every step.
4. Set **What is failing** to `POST /v2/feedback/batch`. The advice becomes **Turn off offline_batch. No rollback needed.**
5. Press **Reset sample data**, then set **Minutes to a tested hotfix** to `10`. The advice becomes **Do not roll back. Ship the hotfix, 10 min.**

## What it does

| Part | What it does |
|---|---|
| Advice | Picks the fastest way out that breaks nothing, and says why |
| Ways out | Compares rollback, Git revert, down migration, repaired rollback, flag and hotfix |
| Rehearsal | Shows what fails after each step. Steps can be left out, moved, and their SQL edited |
| Release files | 17 files you can paste over or upload: Argo CD, Kubernetes, ECS, ECR, Terraform plan, MySQL, OpenAPI, flags, app calls, time estimates |

## How the AI is kept honest

- **The rehearsal decides, not the model.** **Draft repair with AI** may only suggest SQL for one step. The advice comes from rules.
- **Every suggestion passes five checks.** MySQL would accept it, nothing is dropped, renamed or narrowed, no table copy blocks writes, and every statement of the old and the running release still works. SQL typed by hand is shown the same checks.
- **A rejected answer goes back once with its errors.** After a second failure the planner's own rules write the repair, and the rejected SQL is shown.
- **It works without a model.** The screen says whether a model or the rules wrote the SQL.
- **The rules were compared with a real server.** 91 cases and every sample statement were run on MySQL 8.0.46. The tests require the same error code, error text and `ALGORITHM`.

![The rehearsed repair, step by step](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/rollback-path-planner/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  B[Browser holds the files] -->|files with every request| A[FastAPI]
  A --> R[bundle.py reads the files]
  R --> P[plan.py builds the ways out]
  P --> S[rehearse.py runs each step]
  S --> Q[schema.py and queries.py check the SQL]
  A --> D[ai.py asks for repair SQL]
  D -->|optional| M[OpenAI-compatible model]
  D -->|five checks| Q
```

## Stack

| Layer | Choice |
|---|---|
| Rules and API | Python 3.11, FastAPI, Pydantic, PyYAML |
| Screen | TypeScript, React 18, Vite |
| AI | Any OpenAI-compatible endpoint, called with httpx |
| Tests | pytest, Vitest, answers recorded from MySQL 8.0.46 |

## Run it

Needs Python 3.11 and Node 22.

```bash
(cd web && npm ci && npm run build)
python3.11 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
export LLM_GATEWAY_URL=...   # optional
uvicorn rollbackpath.main:app --port 8080
```

The same check runs before a merge. It ends with 1 when no rehearsed rollback works:

```bash
python -m rollbackpath src/rollbackpath/sample
```

## Technical details

- **Privacy:** the server stores no files. The browser tab holds them and sends them with each request. With a model connected, **Draft repair with AI** sends table definitions and SQL statements to it.
- **Limits:** 600 KB per request, 1,500 statements per file, 60 model calls an hour. Times are estimates from `settings.yaml`, not measurements.
- **What is not known is not passed.** A missing or unreadable file is named on the screen, and the verdict becomes "Works, not all checked".
- **SQL covered:** common `SELECT`, `INSERT`, `UPDATE`, `DELETE` and table changes. A `WITH` query is reported as not checked. A view, trigger or procedure in the migration stops the check with a message. Costs follow MySQL 8.0.29 or later.
- **No honest repair:** a dropped column, or a renamed one the old release writes, gets no invented fix. The advice is then to fix forward.
- **Tests:** the hand-worked sample, a missing and a moved step, rejected model answers, wrong input and parallel visitors. `tests/record_mysql.py` records the MySQL answers again.
- **Not included:** message formats between services, live access to a cluster, and running the steps for you.
