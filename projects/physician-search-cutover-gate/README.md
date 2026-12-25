# Physician search cutover gate

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://physician-search-cutover-gate-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![React](https://img.shields.io/badge/React-61DAFB?logo=react&logoColor=black)](https://react.dev/)

Recruiters search for doctors on an old web page that is being rebuilt. A coding agent can
write the new database query in seconds, but someone has to decide whether it is safe to
ship. This screen runs each draft beside the old page and says which may go out.

**Live demo: [physician-search-cutover-gate-demo.tanglement.dev](https://physician-search-cutover-gate-demo.tanglement.dev)**

All physicians are invented.

![A draft blocked because it shows people who asked not to be contacted](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/physician-search-cutover-gate/docs/main.webp)

## Try it

1. The page opens on **Review drafts** with draft1.sql. It finds the same people as the old page and is still Blocked: both show physicians who asked not to be contacted.
2. Press the draft2.sql card, then "to read" in the Differences column. It lost people who finish in the year asked for, and residents with no licence yet in their home state.
3. Press the draft3.sql card. It is Blocked because a sort value chosen by the caller is pasted into the SQL.
4. Press the draft4.sql card, then **Sign off these differences**. The status changes from Needs sign-off to Ready to cut over.
5. Press **Physician search**. It shows the new search, and under it anyone the old page would show but must not.

## What it does

| Part | What it does |
|---|---|
| Review drafts | Shows four drafts, each with its status and findings |
| Saved recruiter searches | Compares old and new results for five searches |
| Note back to the agent | Names the broken rule and the evidence |
| Physician search | Runs the fourth draft with your filters |

## Why it is built this way

- **Matching the old page is not enough.** The gate checks the contact rule on its own, so a faithful copy of the old fault is blocked. The limit: it is checked on the five saved searches.
- **The gate looks for a parameter pasted into executed SQL.** It reads the procedure text, and this blocks draft3. The limit: it is a text pattern, so comments or other ways of joining text can hide one.
- **A sign-off cannot release a blocked draft.** It only accepts differences the contact rule explains. The limit: there is no sign-in, and the sign-off is not stored.
- **A test compares the written rules with the checks.** It reads the numbered headings in AGENTS.md against the list in the code. The limit: it compares names, not behaviour.

![Differences on a saved search, each with its reason](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/physician-search-cutover-gate/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  D[Draft procedure] --> N[New results]
  O[Old page query] --> R[Old results]
  N --> G{Gate}
  R --> G
  D --> G
  G -- rule broken --> B[Blocked, note to agent]
  G -- explained differences --> S[Person signs off] --> Y[Ready]
```

## Stack

| Part | Used |
|---|---|
| Language | Python 3.11 or later, TypeScript and T-SQL |
| Server | FastAPI and Uvicorn |
| Page | React 18, built with Vite |
| Data | SQLite in memory for the live page |
| Procedure tests | SQL Server 2022 |

## Run it

Needs Python 3.11 or later and Node with npm.

```bash
cd web
npm ci
npm test
npm run build
cd ..
pip install -e ".[dev]"
pytest -q
uvicorn cutover.api:app --port 8080
```

Open http://localhost:8080. The SQL Server tests are skipped when `MSSQL_PORT` is not set.

## Technical details

- **Rules.** R1: never show a physician who asked not to be contacted. R2: no SQL text built from caller input. R3: return the same physicians as the old page unless R1 explains the difference.
- **What runs where.** The live page runs the query inside each procedure file on SQLite. The SQL Server tests run the whole procedures and compare which physicians come back, and in what order.
- **The old page.** Its ColdFusion code is shown but not run. Its query is rebuilt in Python with bound values.
- **Drafts.** The four drafts are written by hand. No model is called.
- **Privacy.** All records are generated from a fixed seed.
- **Limits.** No sign-in, no stored sign-offs, and only two contact fields are considered.
