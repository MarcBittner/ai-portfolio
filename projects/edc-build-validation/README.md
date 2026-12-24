# Study database build and validation desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://edc-build-validation-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)](https://sqlite.org/)

A clinical data team has to turn a written study specification into a database that catches
bad entries, and prove it does before sites start typing. This app does that for a small
cardiac ablation study, then runs queries, an external lab file, a protocol amendment and a
data snapshot on the same database.

**Live demo: [edc-build-validation-demo.tanglement.dev](https://edc-build-validation-demo.tanglement.dev)**

The study, sites, people and subjects are all invented. No AI model is used.

![Edit checks with their SQL, two of them failing validation](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/edc-build-validation/docs/validation.webp)

## Try it

1. On **Build and validate**, press **Run validation**. Two checks fail: one refuses a same-day procedure, one ends the visit window too early. **Sign off and go live** is refused.
2. Press **Reprogram EC02** and **Reprogram EC06**, then **Sign off and go live**. The **Queries** tab now counts the problems found in the entered data.
3. On **Queries**, set **Signed in as** to the coordinator for site 102. On the EC03 row, type `48` in **corrected value**, `transcription error` in **reason**, and press **Answer**. Sign in as the data manager and press **Close**.
4. On **Lab file**, press **Check and load file**. Bad rows are rejected with a reason, and recordings that disagree with the follow-up form raise queries.
5. On **Amendment**, read the impact table and press **Apply amendment**. On **Access and snapshot**, press **Take snapshot** and then **Download the transfer file (CSV)**.

## Screens

| Screen | What it does |
|---|---|
| Build and validate | Each written rule beside its SQL and test results, with sign-off |
| Queries | Query counts and median age by site, answering and closing |
| Lab file | Checks an external ECG file, loads it and reconciles it with the form |
| Amendment | Shows which subjects and endpoints a protocol change touches, then applies it |
| Access and snapshot | Snapshot, transfer file, audit trail, roles and users by site |

## Why it is built this way

- **Test records come from the written rule.** The test builder reads the specification's limits and never the programmed SQL. It only covers the boundary cases it generates for each kind of rule.
- **Sign-off waits for validation.** The server refuses go-live while a test case fails. It does not check that the specification itself is right.
- **Amendment impact is measured.** The amended SQL runs on a copy of the entered data, so the table lists real subjects. It covers only the changes written into this one amendment.
- **Permissions are checked on the server.** A coordinator can answer queries only for their own site. There is no login: the visitor picks a user from a list.
- **An edited audit entry shows.** Each entry is hashed together with the one before it. Someone who rewrote the whole chain would not be caught.

![Amendment impact: new queries, cleared queries and the migration](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/edc-build-validation/docs/amendment.webp)

## Architecture

```mermaid
flowchart LR
  S[Written specification] --> B[Programmed edit checks, SQL]
  S --> T[Boundary test records]
  T --> V{Validation}
  B --> V
  V -->|all pass| L[Live study database]
  F[External ECG file] --> L
  A[Protocol amendment] --> L
  L --> Q[Queries and metrics]
  L --> X[Snapshot and transfer file]
```

## Stack

| Part | Choice |
|---|---|
| Server | Python, FastAPI |
| Database | SQLite, held in memory, one per visitor |
| Edit checks | SQL generated from the specification |
| Screen | Plain HTML, CSS and JavaScript |
| Tests | pytest, ruff |

## Run it

Needs Python 3.11 or newer.

```sh
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest
uvicorn edcdesk.app:app --port 8080
```

Then open `http://localhost:8080`.

## Technical details

**Privacy.** A random visitor id held in the browser tab keeps each visitor's database apart. Nothing is written to disk. The snapshot download is marked private and not to be stored.

**Limits.** At most 200 visitor databases are held; the oldest is dropped first. A restart clears them all. The lab file takes at most 200 rows.

**Data.** Ten invented subjects at three sites, three forms and eight edit checks. Two checks are programmed wrongly on purpose so validation has something to find. The amendment adds one field, one check and one endpoint.

**Tests.** `tests/test_app.py` covers the two planted faults, the queries raised at go-live, site permissions, the audit chain, the lab file, the amendment and visitor separation.

**Not included.** This is not a validated system and makes no claim of compliance with any regulation. It has no electronic signatures, no real accounts, no CRF completion guidelines and no connection to an EDC product.
