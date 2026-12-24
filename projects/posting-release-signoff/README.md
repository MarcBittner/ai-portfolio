# Posting Release Sign-off

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://posting-release-signoff-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)](https://sqlite.org/)
[![React 18](https://img.shields.io/badge/React-18-149ECA?logo=react&logoColor=white)](https://react.dev/)

A banking platform updates the service that posts deposits. Halfway through, a server dies, old and new versions run side by side, and a member's $250 lands twice.
For the architect who signs that release, this tool runs its own SQL through hundreds of such cases first. It says ready or hold, shows the shortest way to break the release, and looks for a repair.

**Live demo: [posting-release-signoff-demo.tanglement.dev](https://posting-release-signoff-demo.tanglement.dev)**

All institutions, accounts and releases are invented.

![The hold verdict, the grid of old and new versions, and the failing order step by step](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/posting-release-signoff/docs/screenshot.png)

## Try it

1. **Round 1: as submitted** is open and on **Hold**. **The shortest way to break it** replays one deposit until account 20417 shows $1,500.00 instead of $1,250.00.
2. Under **What must be true**, press **One institution's deposits never change another's**. A second institution's deposit with the same number vanishes.
3. Open **Round 2: after review** and press **Sign off rolling deploy**. It is refused: 56 cases still post a deposit twice. Press **Look at that plan**: **Drain and switch** passes. Set **Deposits arriving a minute** to 1400: the pause is too long, so that plan is on hold too.
4. Select **Rolling deploy**, press **Find a repair**, then **Use this repair**. The page replays a crash during the rollout: one ledger entry, $1,250.00.
5. Press **Sign off rolling deploy** again. **Download sign-off record** saves the record for that exact file.

## What it does

| Part | What it does |
|---|---|
| Verdict | Ready or Hold for the chosen plan, with the simplest failure |
| Rolling deploy, Drain and switch | Two ways to ship, each judged for the rollout and for the rollback |
| What the pause costs | Deposits waiting and minutes until the queue is back to normal |
| Where it breaks | Which pair of versions saw the deposit, and how many cases fail |
| The shortest way to break it | Each statement and the ledger, balance and announcements after it |
| The release file | The SQL itself. Edit it, or paste yours, and press **Run the drill** |

**Column rename** is a third release. The built-in rules have no repair for it, and the page says so.

## How the AI is kept honest

- **The database decides, not the model.** Each case runs the real migration, handlers and rollback in a new database, and the verdict is read from the rows left behind. That database is SQLite, not your production one.
- **A model's repair must pass every case.** If one case fails, its answer is thrown out and the page says why. Passing proves these cases, not all possible ones.
- **A model's repair may not drop a table or the announcement.** It may change only the migration, the new handler and the rollback. The check compares table names and `PUBLISH`. It does not judge intent.
- **It works without a model.** Built-in rules try four known edits and keep the smallest set that passes. The page names the source.
- **Isolation is measured.** Each institution must end exactly as it does when it is alone on the platform. The drill uses two, with one account each.

![A repair as changed lines, with its source and the reason for each edit](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/posting-release-signoff/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  B[React page] --> A[FastAPI]
  A --> P[Release file parser] --> E[Drill engine]
  E -->|one new database per case| S[(SQLite in memory)]
  A --> R[Repair]
  R -->|proposal| M[Language model, optional]
  R -->|each candidate| E
  C[Command line gate] --> P
```

## Stack

| Layer | Choice |
|---|---|
| Engine and API | Python 3.11, FastAPI, SQLite |
| Page | TypeScript, React 18, Vite |
| Model | Optional, an OpenAI-compatible address that needs no key, called with httpx |
| Tests | pytest, ruff |

## Run it

Needs Python 3.11 and Node 22.

```bash
cd projects/posting-release-signoff
python3 -m venv .venv
. .venv/bin/activate
pip install -e ".[dev]"
cd web
npm ci
npm run build
cd ..
pytest -q
python -m uvicorn postdrill.main:app --port 8080
```

As a pipeline gate, exits with 1 on hold:

```bash
python -m postdrill src/postdrill/samples/2-after-review.sql --plan rolling
```

## Technical details

- **Faults:** a crash after each statement, a late resend, and an instance that hangs outside a transaction and wakes up later. Each case has at most one such fault. Some then roll back and send the deposit again.
- **Limits:** lock times, load and isolation levels are not tested. The drill knows three sample deposits and one opening balance.
- **Sign-off:** the server runs the drill again before it signs. The record holds the file's SHA-256, no name. The command line gate checks the cases, not the pause.
- **Model:** set `LLM_GATEWAY_URL` to the address before `/v1/chat/completions`, and `LLM_MODEL` if it needs one. The limit is 40 calls an hour.
- **Your own rules:** `-- @check` and one SELECT that returns the violations.
- **Privacy:** nothing pasted is stored. With a model connected, **Find a repair** sends it the file.
- **Pasted SQL:** runs in memory with limits on size, work and time.
- **Tests:** expected results were worked out by hand. They include wrong input, parallel visitors and a wrong model.
- **Not included:** sign-in, history, a real deployment.
