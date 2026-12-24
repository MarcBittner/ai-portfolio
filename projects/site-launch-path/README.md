# Site Launch Path

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://site-launch-path-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![React 18](https://img.shields.io/badge/React-18-20232A?logo=react&logoColor=61DAFB)](https://react.dev/)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![PostgreSQL](https://img.shields.io/badge/PostgreSQL-4169E1?logo=postgresql&logoColor=white)](https://www.postgresql.org/)

Opening a drone delivery site takes a lease, a design, several permits, construction, equipment
and test flights, owned by several teams. This app works out when each site can go
live, which task is holding that date, and who owns it.

**Live demo: [site-launch-path-demo.tanglement.dev](https://site-launch-path-demo.tanglement.dev)**

All sites, teams, dates and updates are invented.

![Four sites with forecast launch dates, and the plan of one that is late](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/site-launch-path/docs/main.webp)

## Try it

1. Press **Reset sample data**. The headline says 1 of 4 sites will miss its target date and 1 is blocked.
2. Click the PHX-01 site, **Mesa rooftop dock**. It is 3 days late, and the chain that sets its date starts at the zoning permit.
3. Under **Update from an outside system**, leave **About** on the zoning permit, **Says** on **delayed** and **Days from today** on 41. Press **Send update**: 24 days late. Press **Send the same update again**: it is marked as a duplicate and the date stays.
4. Set **Says** to **approved** and press **Send update**. The site is now 5 days early, and the factory equipment sets the date.
5. On **Pour the pad and run power**, press **Complete**. It is refused, because the building permit is still open. Press **Override**, type a reason into **Reason (10+ characters)** and press **Mark done**. The reason appears under **History**.

## What it does

| Part | What it does |
|---|---|
| Forecast live | The earliest launch date for each site, and the days early or late |
| Holding the date | The task to act on first, and its team |
| Update from an outside system | Sends a permit or factory message: delayed, approved or rejected |
| Stage | The stage of the site's first open task |
| Task board, shown after you pick a site | 12 tasks in six stages, with those that set the date marked |
| History | The last 20 entries for the site: who, what happened and a hash |

## Why it is built this way

- **The launch date is calculated, not typed in.** It is the longest path through the open tasks, and a date from outside replaces a planned duration. Planned durations are fixed. A rejected permit counts only its planned days, so a blocked site can still look early, as TUL-03 does.
- **A repeated or older message does not move the plan.** Each update carries an ID and a sequence number, and the site is locked while one is applied. Six copies sent at once gave one applied and five duplicates. The app trusts the sender's numbers: a wrong message with a newer number is applied.
- **An early approval waits for a person.** If an earlier task is still open, the approval is logged and the task stays open. It is not picked up later by itself. The sender has to send it again under a new ID, or a person closes the task with **Override**.
- **Editing a history entry is detected.** Each entry is hashed together with the one before it, and the screen says when the chain is broken. It does not notice a deleted last entry, or someone who rewrites the whole chain.

![The history after an override, with its reason and entry hashes](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/site-launch-path/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[React page] --> A[FastAPI]
  A --> U[Update rules: ID, sequence, earlier tasks]
  U --> D[(PostgreSQL)]
  D --> F[Longest path forecast]
  F --> B
  A --> H[Hash-chained history] --> D
```

## Stack

| Layer | Choice |
|---|---|
| Screen | TypeScript, React 18, built with Vite |
| API | Python 3.11, FastAPI, Pydantic |
| Data | PostgreSQL, with plain SQL through psycopg |
| Tests | pytest against a real PostgreSQL, Vitest for the screen logic |

## Run it

Needs Python 3.11 or newer, Node 22 and an empty PostgreSQL database. The app and its tests drop and recreate their tables in that database. Run this in `projects/site-launch-path`.

```bash
cd web
npm ci
npm test
npm run build
cd ..
python3 -m venv .venv
. .venv/bin/activate
pip install -e ".[dev]"
export DATABASE_URL=postgresql://postgres@localhost:5432/sitepath
pytest
python -m sitepath
```

Then open http://localhost:8080.

## Technical details

- **Overrides:** a task can be closed early with a written reason. The server asks for at least 10 characters and does not judge them.
- **Outside tasks:** permits, equipment and the electrical inspection have no **Complete** button. An update or an override closes them.
- **Privacy:** there is no sign-in. Visitors share the sites and can reset them.
- **Data:** four sample sites, placed relative to today and reloaded at each start.
- **Tests:** cover the forecast, repeated and older updates, held approvals, overrides, an edited history entry and bad input.
- **Limits:** durations are calendar days, and the plan is the same 12 tasks for each site.
- **Not included:** links to a real permit portal or factory system, sign-in, a message queue, schema migrations.
