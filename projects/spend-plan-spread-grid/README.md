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

1. The page opens with `-1,200,000` typed in on **Field Operations**. Choose **Compare: plain proportional spread**. The grid turns red: 154 cells fall below obligated or committed money, and 84 cells in closed months are rewritten.
2. Choose **Spread around held money**, then press **Apply entry**. The headline says your draft brings every office within its allotment.
3. Press **Let the contracts analyst publish first**, then **Publish**. The server refuses, because the plan has moved to version 2.
4. Merging cell by cell leaves the office $130,998 over its allotment. Keeping your cells goes below a new commitment. Press **Replay my entries**, then **Publish**.
5. Type `10m` in **New total or change**. The grid names the lowest total it can reach and what holds it there.

## What it does

| Part | What it does |
|---|---|
| Entry bar | Takes a total (`17.2m`), a change (`-1.2m`) or a percentage (`-5%`) and previews it before it is applied |
| Quarter table | Planned money against the allotment, from October through each quarter |
| Grid | Offices, programs and object classes by year, quarter and month. **Lock** keeps a row and period as it is for the later entries of this draft |
| Your draft | The entries in order. Remove one, and the rest are worked out again |
| Version conflict | Three ways to continue, each with its result |
| Use my own lines | Loads pasted rows or a CSV. **Download CSV** gives the same format back |

## Why it is built this way

- **A draft stores what was typed, not the cells that came out.** "Take $1,200,000 out" can be worked out again on a newer plan. Only the two cell-by-cell conflict choices store cells.
- **The spread meets held money, closed months and allotments together.** Cells keep their proportions unless held money stops them. A quarter that would pass its allotment is fixed at the limit, and the rest is solved again. An office that is already over may stay over, but not by more.
- **A refusal gives a number that works.** The lowest or highest total that fits is offered as a button. When the whole selection is closed or locked there is no such number, and the grid says so.
- **The server checks each publish itself.** The Python and JavaScript rules are tested on the same hand-worked cases in `tests/rule_cases.json`. Your own lines are checked in the browser only.
- **Sending a draft again does not publish it twice.** Each draft carries an id. If the connection drops, sending it again returns the first result. The server remembers the ids of the last 30 versions of a plan.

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
| Grid | JavaScript web component with no framework, types checked by `tsc` |
| Build | Vite |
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

- **Custom widget:** `/widget/spend-plan-grid.json` is a manifest in the SAP Analytics Cloud custom widget format, with the script's address and hash filled in. It has been tried on a separate page, not in a tenant.
- **Held money:** obligated plus committed. Projected pay counts as committed.
- **Allotments:** they add up over the year, so unused money carries into the next quarter.
- **Two feeds:** the plan (JSON) and the commitments (XML) must report the same version. If the commitments do not load, entries are switched off.
- **Large plans:** only rows in and near view are drawn. The limit is 5,000 lines.
- **Privacy:** no sign-in. Your own lines stay in the browser tab and are not sent. Each link has its own copy of the sample; anyone with it can edit.
- **Restarts:** published versions are in memory, for the 300 links used last. After a restart the sample is back, and an open draft can be replayed.
- **Tests:** hand-worked spreads, 400 random plans, ten publishes at once and a restart.
- **Not included:** user roles, approval steps, several funds, more than one fiscal year.
