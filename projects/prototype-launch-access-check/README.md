# Can this prototype go live? A launch check for who can reach what

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://prototype-launch-access-check-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![React 19](https://img.shields.io/badge/React-19-61DAFB?logo=react&logoColor=black)](https://react.dev/)
[![PGlite](https://img.shields.io/badge/PGlite-4169E1)](https://pglite.dev/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A colleague builds a product with an AI coding tool, and it works. Nobody knows who can read the learners' names in it.
This page builds the product's database in your browser, tries to get in as a visitor, an educator and staff, and compares
what they reach with what the team agreed. Then it writes the repair and tries that too.

**Live demo: [prototype-launch-access-check-demo.tanglement.dev](https://prototype-launch-access-check-demo.tanglement.dev)**

The product, the people and the rows are invented.

![The launch decision for the sample, with the faults listed worst first](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/prototype-launch-access-check/docs/screenshot.png)

## Try it

1. Read **Do not ship**: 33 of 78 promises are broken. Press **Show the proof** to see the learners' rows that came back to a visitor, and the request that fetched them.
2. Press **Try the quick fix**. It only switches row level security on. 13 faults close, but educators lose their own learners, and a view still shows names to strangers.
3. Press **Write the repair**. All 78 promises are kept. Under "The repair" you see what changed in each table, and the SQL.
4. Under **Who may do what**, press the line "read: as an educator" for staff in `learners` and choose **every row**. The repair no longer fits. Press **Write the repair** again: the check now says that the progress view would show staff the names too, which the agreement forbids.
5. Press **Real people use it**, then **As built**. The same leak now means **Take it offline now**, with the steps for the first hour.

## What it does

| Part | What it does |
|---|---|
| Decision | Ship, do not ship, not yet or take it offline, with the reason and the next steps |
| What is wrong, worst first | Each leak or lockout with the rule that caused it, the request and the answer |
| Who may do what | The agreement per table and person. Change a line and the check runs again |
| The repair | The quick fix, a repair written from the agreement, or your own SQL, tried on a fresh copy |
| Launch note | A text for the product manager: decision, reasons, repair, agreement, open points |
| Check your own SQL | Paste migrations or a schema dump. Empty tables get invented rows |

## Why it is built this way

- **It tries the door instead of reading the lock.** Each promise is a request with a role and a session, run in PostgreSQL compiled to WebAssembly and rolled back. The limit: writes are tried on up to 6 rows a person may touch and 6 they may not.
- **Being locked out counts as a fault.** The expected rows come from the agreement and not from the rules, so a fix that is too tight shows up. The limit: the agreement is only as good as the people who wrote it, and for pasted SQL it starts as a guess you have to confirm.
- **It tries what row rules miss.** Setting your own role to staff, handing a row to somebody else, writing through a view, changing rows without a filter, and writing a role into your own account. The limit: functions with their owner's rights, files and public buckets are listed for a person to read.
- **An untested promise is not a kept one.** If no sample row can show a leak, the line says "not tried" and the decision stays open.
- **Pasted SQL stays in the tab.** The server has no route that takes data, and the page's security policy lets it connect only to its own address. The limit: the tab's session storage keeps the text until you close the tab.

![The access list after the written repair](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/prototype-launch-access-check/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  P[React page] --> W[Web worker: run.ts]
  W --> D[(PGlite in the browser)]
  W --> C[check.ts: requests as each person]
  C --> D
  P --> E[decide.ts: launch decision]
  P --> R[repair.ts: rules from the agreement]
  R --> W
  S[FastAPI] -- built files --> P
```

## Stack

| Layer | Choice |
|---|---|
| Page | TypeScript, React 19, Vite |
| Database | PGlite in a web worker, with the roles and `auth` functions a migration expects |
| Server | Python, FastAPI, Uvicorn: built files and `/health` |
| Tests | Vitest against PGlite, pytest, ruff |
| Container | Docker |

## Run it

Needs Python 3.11 or newer and Node 22.

```bash
cd projects/prototype-launch-access-check
python3 -m venv .venv
. .venv/bin/activate
pip install -e ".[dev]"
cd web
npm ci
npm test
npm run build
cd ..
pytest
python -m uvicorn launchcheck.main:app --port 8080
```

Then open http://localhost:8080.

## Technical details

- **First view:** the page shows a stored result of the sample while the database loads, says so, and replaces it with a run in your browser. A test compares the two.
- **Tests:** the expected result for each line of the sample was worked out by hand before the engine was written.
- **Platform:** the check makes only the parts of Supabase that access depends on. It is not a copy of the service.
- **Repair:** tables that keep their promises are left alone. In a broken table the old rules are replaced.
- **Endless SQL:** a check is stopped after 45 seconds.
- **Left out:** connecting to a real project, because that needs a secret key on a public page.
- **Main choice:** running the database, not scanning the SQL text. A scanner cannot tell that an educator lost access.
- **At ten times the size:** the limit is 60 tables and views. Beyond it, run the same check in CI against a real copy.
- **Personal data:** none is stored on the server. Do not paste real learners' rows: student privacy law and partner agreements still apply to a copy in a browser.
