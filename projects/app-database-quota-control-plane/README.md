# App database service with quotas

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://app-database-quota-control-plane.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)](https://www.sqlite.org/)
[![Pydantic](https://img.shields.io/badge/Pydantic-E92063?logo=pydantic&logoColor=white)](https://docs.pydantic.dev/)

A developer describes an app in plain words and gets a small database for it, with
limits on size, query time, rows and request rate. The page then lets you misbehave as
that app and see what stops you.

**Live demo: [app-database-quota-control-plane.demo.tanglement.ai](https://app-database-quota-control-plane.demo.tanglement.ai)**

All apps and data are invented, and are lost when the service restarts.

![A new database with its tables and two apps side by side](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/app-database-quota-control-plane/docs/main.webp)

## Try it

1. Press **Create database**. The page shows the tables and says whether a model or a template wrote them.
2. Click a table name next to **Run** to read its rows.
3. Press **Run an endless query**, then **Open another app's database**, then **Send 60 requests at once**. Each shows how it was stopped and whether `poll-bot` still answers.
4. Press **Fill the disk**. The page shows how many uploads were written.
5. Press **pro**, then **Fill the disk** again. The app can write more.

## What it does

| Part | What it does |
|---|---|
| Describe your app | Drafts the tables, creates the database and adds sample rows where they fit |
| Query it | Runs one SQL statement as the selected app |
| Be a bad neighbour | Four drills, each followed by a query on `poll-bot` |
| Change the plan | Moves an app to pro, or back to free if its data fits |

## How the AI is kept honest

- **The draft is tried first.** It is built in a throwaway database, and only table and index statements are kept. Limit: a reply whose content is null can make the request fail.
- **A draft is used only if what is kept of it builds.** Otherwise a template is used. Limit: broken parts can be dropped without notice, and some broken gateway replies make the request fail.
- **Operations are allowed by kind.** SQLite's authorizer lets through a short list, so the text of a statement is not searched. Limit: views and functions are on the list.
- **Each app has its own database.** Attaching another is switched off. Limit: visitors are told apart by a value the browser sends, and whoever sends the same value sees the apps.

![A drill stopped at the quota while the other app still answers](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/app-database-quota-control-plane/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[api.py]
  A --> C[control.py: apps and drills]
  C --> E[engine.py: one SQLite database per app]
  E --> R[ratelimit.py]
  C --> L[llm.py: schema draft]
  L --> E
  L -.optional.-> G[Model gateway]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python, FastAPI, Pydantic, Uvicorn, one static HTML page |
| Data | SQLite databases held in memory |
| AI | Optional chat-completions gateway, called with the standard library |
| Tests | pytest and ruff |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/app-database-quota-control-plane
python3 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
pytest -q
python -m ruff check src tests
uvicorn appdb.api:app --port 8080   # open http://127.0.0.1:8080
```

Set `LLM_GATEWAY_URL` to a gateway that accepts chat-completions requests for a model
draft. Without it a template is used. The request sends no key and no model name.

## Technical details

- **Plans:**

| Limit | free | pro |
|---|---|---|
| Storage | 256 KB | 2048 KB |
| Requests per second (burst) | 5 (10) | 20 (40) |
| Time per query | 100 ms | 400 ms |
| Rows returned | 100 | 1000 |

- **How limits work:** a page count cap for storage, a progress handler for time, a capped fetch for rows and a token bucket for rate. The disk drill skips the rate limit, and a plan change refills it. Time is checked every 500 engine steps, so a statement with slow functions can run much longer.
- **Sizes:** a stored value or row is capped at 100,000 bytes and a statement at 4000 characters.
- **Apps kept:** up to 5 databases for each visitor, one of them the other app, for up to 40 visitors.
- **Shared memory:** SQLite's memory is capped at 64 MB for the whole server. When it is full, even reads can fail.
- **Privacy:** with a gateway set, the app description is sent to it, with the address from the forwarding header, if there is one. Do not type personal details.
- **Not included:** sign-in, saving to disk, backups or more than one server.
