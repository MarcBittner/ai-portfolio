# Game night release desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://game-night-release-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![React](https://img.shields.io/badge/React-20232A?logo=react&logoColor=61DAFB)](https://react.dev/)

A streaming and ticketing team wants to release a new GraphQL API before Friday's games. The new apps are ready for it, but phones and TVs keep old versions for months. This page checks the release against what each installed version asks for, and says what to ship, what to bridge and what to hold.

**Live demo: [game-night-release-desk-demo.tanglement.dev](https://game-night-release-desk-demo.tanglement.dev)**

The apps, the schemas, the audience and the costs are invented.

![Three ways to release with their failures and costs, and the query that would break](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/game-night-release-desk/docs/screenshot.png)

## Try it

1. Read the answer under the headline, then compare the three cards. **Ship it all** breaks 8 installed versions and costs $1,027,905 on Friday. **Ship with bridges** breaks none and holds back $7,000 a week of the $39,000.
2. Look at the open row, **Season passes**. The ticket price changes from cents to dollars. The old query is still valid, so query validation says nothing, but five versions cannot read the answer.
3. Set **Engineer hours before the freeze** to 14. Two features are bridged and four are held. Set it back to 24.
4. Under **Apps in use**, force the update for fan-ios 4.8 and fan-android 4.9. **Schema cleanup** changes from Hold to Ship, and 9,521 sessions meet an update screen first.
5. At the bottom, press **Paste a faulty example**, then **Check this schema**. The page names the removed field and the one that can now be missing. **Paste this page's bridge** passes.

## What it does

| Part | What it does |
|---|---|
| Three cards | Failing screens, refunds and lost sales, and the worth held back |
| What goes out | Ship, bridge or hold for each feature, with the query that breaks. |
| Apps in use | Sessions of four Fridays per version, and what a forced update would change |
| When each change is safe without a bridge | Fridays until the old versions are nearly gone |
| Before the next app goes to the stores | What an app that is built but not released has to change |
| Hand the bridge to a coding agent | A written task, and a check of the schema that comes back |
| Use your own files | Two schemas, the queries of your apps and three small tables |

## Why it is built this way

- **A valid query can still break an app.** In the sample, 3 of 6 breaking changes pass GraphQL validation: a price that becomes a decimal, a team that can be missing and a status the app has never seen. So the page judges the answer too. A schema diff tool can flag these, but it knows no hours or audience.
- **The bridge is written and then tested.** The page builds a schema with old and new forms together, and runs each installed query against it. The card is green only if that passes, and an app whose queries are not in the list keeps it from turning green. This tests the schema, not the server code.
- **Hours go where they are worth most.** It tries every combination of bridges that fits the hours before the freeze and keeps the one with the most worth. The hours and the worth are your estimates.
- **A coding agent's work gets the same check.** An agent can hand back a schema that breaks nobody because it left the work out. So the page also looks for each requested field. It does not read the agent's code.
- **No model decides.** The verdict follows from the two schemas and the queries. A change that the schema does not show stays unseen.

![The task for a coding agent, and a returned schema that is sent back](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/game-night-release-desk/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  A[Schema today and proposed] --> J[Judge each query]
  Q[Queries per app version] --> J
  J --> P[Planner: hours, worth, sessions]
  P --> B[Bridge schema] --> J
  P --> T[Task for a coding agent] --> R[Returned schema] --> J
```

## Stack

| Layer | Choice |
|---|---|
| Page and rules | TypeScript, React 19, graphql-js, Vite |
| Server | Python 3.11, FastAPI, uvicorn. It only serves the built page |
| Tests | Vitest for the rules, pytest and ruff for the server |

## Run it

Needs Node 22 and Python 3.11 or newer.

```bash
cd web
npm ci
npm test
npm run build
cd ..
pip install -e ".[dev]"
pytest -q
uvicorn releasedesk.main:app --app-dir src --port 8080
```

## Technical details

- **Privacy:** the check runs in your browser. Your files stay in the browser tab and are not sent to the server.
- **What counts as breaking:** a refused query, an answer of another type, and a value that can be missing or new. For the last group the page counts screens but no dollars.
- **Assumption:** an app is strict. It reads each value in the type it was built for.
- **Counts:** last Friday's sessions, times the audience you choose, times the share of sessions that open the screen.
- **Forecast:** each version keeps falling at the pace of the last four Fridays. One that grows counts as steady.
- **Not included:** sign-in, and a connection to a live API or an app store.
