# Spend Plan Spread Grid

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://spend-plan-spread-grid-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![JavaScript](https://img.shields.io/badge/JavaScript-F7DF1E?logo=javascript&logoColor=black)](https://developer.mozilla.org/docs/Web/JavaScript)
[![Vite 6](https://img.shields.io/badge/Vite-6-646CFF?logo=vite&logoColor=white)](https://vite.dev/)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A budget analyst has to take $1,200,000 out of an office's plan. Typing a lower total into a planning
table spreads the cut over every month, including months where the money is already promised. This
grid spreads the cut only where money is still free, and keeps it right when a colleague changes the
same plan first.

**Live demo: [spend-plan-spread-grid-demo.tanglement.dev](https://spend-plan-spread-grid-demo.tanglement.dev)**

All offices, programs and amounts are invented.

![The planning grid with a cut spread around held money](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/spend-plan-spread-grid/docs/screenshot.png)

## Try it

1. The page opens on **Field Operations, full year** with `-1,200,000` typed in. Choose **Compare: plain proportional spread**. The grid turns red: 154 cells fall below obligated or committed money, and 84 cells in closed months are rewritten.
2. Choose **Spread around held money**, then press **Apply entry**. The total is the same, no cell is below held money, and the office meets its allotment in every quarter.
3. Press **Let the contracts analyst publish first**, then **Publish**. The server refuses, because the plan has moved to version 2.
4. Read the three choices. Merging cell by cell leaves the office $130,998 over its allotment. Keeping all your cells goes below a new commitment. Press **Replay my entries**, then **Publish**.
5. Type `10m` in **New total or change**. The grid names the lowest total it can reach and what holds it there.

## What it does

| Part | What it does |
|---|---|
| Entry bar | Takes a total (`17.2m`), a change (`-1.2m`) or a percentage (`-5%`) on any row and period, and previews it before it is applied |
| Quarter table | Planned money against the allotment, from October through each quarter |
| Grid | Offices, programs and object classes by year, quarter and month. **Lock** keeps a row and period as it is |
| Your draft | The entries in order. Each one can be removed, and the rest are worked out again |
| Version conflict | Shows the result of three ways to continue, before you choose one |
| Use my own lines | Loads pasted rows or a CSV file with the same rules. **Download CSV** gives the same format back |

## Why it is built this way

- **A draft stores what was typed, not the cells that came out.** "Take $1,200,000 out" can be worked out again on a newer plan. A list of changed cells cannot.
- **The spread meets every limit at once.** Cells keep their proportions unless held money stops them. When a quarter would pass its allotment, those quarters are fixed at the limit and the rest is solved again. Totals match to the dollar.
- **A refusal gives a number that works.** The grid works out the lowest or highest total that fits and offers it as a button.
- **The server checks every publish itself.** The rules exist in Python and in JavaScript. Both test suites read the same hand-worked cases in `tests/rule_cases.json`.
- **A lost answer cannot publish twice.** Each draft carries an id. If the connection drops, the draft is frozen, and sending it again returns the first result.

![Three ways to continue after a version conflict, each with its result](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/spend-plan-spread-grid/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  A[Host page: app.js] -->|properties and methods| W[spend-plan-grid element]
  W -->|onDraftChange, onSelect| A
  W --> E[Spread and draft replay in the browser]
  A -->|plan as JSON| S[FastAPI]
  A -->|commitments as XML| S
  A -->|publish with version and draft id| S
  S --> R[rules.py] --> M[(Published versions in memory)]
```

## Stack

| Layer | Choice |
|---|---|
| Grid | JavaScript web component with no framework, type-checked by TypeScript through JSDoc |
| Build | Vite, one bundle for the page and one for the grid alone |
| Server | Python 3.11, FastAPI, Pydantic |
| Tests | Vitest with jsdom, pytest |

## Run it

Needs Docker.

```sh
docker build -t spend-plan-spread-grid .
docker run -p 8080:8080 spend-plan-spread-grid
```

For the tests, with Python 3.11 and Node 22:

```sh
pip install -e ".[dev]" && pytest -q
cd web && npm ci && npm run typecheck && npm test
```

## Technical details

- **Custom widget:** `/widget/spend-plan-grid.json` is a manifest in the SAP Analytics Cloud custom widget format, with the script's address and SHA-256 hash filled in. The element has the matching properties, methods, events and lifecycle calls. It has been loaded on a separate page, not in a tenant.
- **Held money:** obligated plus committed. Projected pay for staff on board counts as committed.
- **Allotments:** they add up over the year, so money unused in one quarter stays available in the next. An office already over may reduce the excess, never increase it.
- **Two feeds, one version:** the plan and the commitments must report the same version. If the commitments do not load, entries are switched off.
- **Large plans:** only rows in view are drawn. Your own lines are limited to 5,000.
- **Privacy:** no sign-in. Your own lines stay in the browser tab and are never sent. Each link has its own copy of the sample, and anyone with that link can edit it.
- **Restarts:** published versions are in memory, so a restart brings back the sample. An open draft stays in its tab and can be replayed.
- **Tests:** hand-worked spreads, 400 random plans checked for totals, limits and proportions, ten publishes at the same moment, a repeated publish and a restart.
- **Not included:** user roles, approval steps, several funds in one plan, and planning across fiscal years.
