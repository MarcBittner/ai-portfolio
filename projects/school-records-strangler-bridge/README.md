# School Records: Move One Route at a Time

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://school-records-strangler-bridge-demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A school-records product has an old app in daily use and a new service that must take over
from it without a risky one-night switch. This demo moves one route: it runs the new service
quietly beside the old one, shows where they disagree, switches over, and switches back.

**Live demo: [school-records-strangler-bridge-demo.tanglement.ai](https://school-records-strangler-bridge-demo.tanglement.ai)**

The students, staff and records are all invented.

![A shadow run showing that the new service would refuse a read the old app allows](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/school-records-strangler-bridge/docs/main.webp)

## Try it

1. Under "1. Sign in as a user of the old app", press **mr.gold**. The page shows what the old sign-in becomes for the new service: a role, a teacher id and a list of scopes.
2. Leave the route on **old app only** and press the S100 read button. The old app returns every column, guardian email included, although this student is not on Mr. Gold's roster.
3. Press **shadow: old answers, new runs quietly** and read S100 again. The old app still answers. The comparison says the new service would have refused.
4. Sign in as **ms.rivera** and read S101. The comparison shows a planted data error: reading level 810 in the old record, 800 in the converted one.
5. Press **new service answers** and read S101: the guardian email is masked. Sign in as **dir.patel** and read it again: name, birth date and email are gone. Then press **old app only**, which is the rollback.

## What it does

| Part of the page | What it does |
|---|---|
| Sign-in | Picks one of three staff users and shows the claims of the new token |
| Choose where the route is served | Serves the student progress route from the old app, in shadow, or from the new service, and counts shadow runs and mismatches |
| Student buttons | Reads one of three students and shows the answer and who served it |
| Shadow comparison | Shows field differences and access differences for a shadow read |
| Audit trail | Shows the latest 30 entries: who asked for which student, and which side served it |

## Why it is built this way

- **One route moves at a time, and going back is one click.** The route has a mode: old, shadow or new. This demo has a single route, and its mode is held in memory and shared by all visitors.
- **Shadow mode compares before users depend on the new service.** The old app answers while the new one handles the same request. The field comparison skips the teacher id and the fields the new service hides or masks, so a wrong guardian email would not show.
- **The new service does not receive the old session id.** The facade issues a token with a role and scopes and passes that on. The token is a lookup key, not signed, and its 900 second lifetime is written down but not checked.
- **The new service limits what a role sees.** A teacher reads only their own roster, with the guardian email masked. A district admin gets no name, birth date or email. In old and shadow modes the old app still returns all columns.
- **Reads leave an audit line.** Reads that return a record, and refusals by the new service, add an audit line. The page shows the latest 30.

![The new service answering a district admin without name, birth date or email](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/school-records-strangler-bridge/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> F[Facade: route mode and audit list]
  F -->|old session id| L[Old app]
  F -->|role and scopes token| N[New service]
  L --> D[(Seeded records in memory)]
  N --> D
```

The new service has no record store of its own. It converts the old record into typed fields and
adds one planted error for S101, standing in for a bad data copy.

## Stack

| Layer | Choice |
|---|---|
| Language | Python 3.11 or newer |
| API | FastAPI, Pydantic, Uvicorn |
| Page | One static HTML file with its own script |
| Data | Seeded records held in memory |
| Tests | pytest with the FastAPI test client |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/school-records-strangler-bridge
./run.sh setup
./run.sh test
./run.sh serve   # http://127.0.0.1:8071
```

## Technical details

- **Code:** `legacy.py` is the old app, with string-typed columns and no per-student check. `modern.py` converts fields, issues tokens and applies access rules. `router.py` holds the route mode, the comparison and the audit list.
- **State:** opening or reloading the page resets it for all visitors, so two people using the demo at once will disturb each other.
- **Protection:** changing the route mode and resetting need no sign-in. The sign-in itself asks for a user name only.
- **Privacy:** no real student records are used.
- **Health:** `GET /health`.
- **Not included:** a database, more than one route, real identity, or a lasting audit log.
