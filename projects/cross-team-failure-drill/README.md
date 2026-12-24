# Cross-Team Failure Drill

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://cross-team-failure-drill-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![React 18](https://img.shields.io/badge/React-18-087EA4?logo=react&logoColor=white)](https://react.dev/)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

Five teams each choose sensible timeouts and retries. Then the AI vendor stops answering, and
together those settings keep a customer waiting for a minute and buy the same search four times.
This app drills the whole journey before it ships and finds the least work that fixes it.

**Live demo: [cross-team-failure-drill-demo.tanglement.dev](https://cross-team-failure-drill-demo.tanglement.dev)**

All services, teams, prices and timings are invented.

![The drill table, a timeline of one failed request and the smallest plan](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/cross-team-failure-drill/docs/screenshot.png)

## Try it

1. Read the top line. All 5 teams pass their own review, and 3 of 10 failure drills fail. The timeline shows one request when `model-provider` stops answering: 24 model calls, 4 paid county searches, and an error after 60.5 s.
2. Press **With the plan**. The same request now ends with a fallback answer after 18.1 s, inside the 25 s promise. The panel on the right lists the 4 changes and what breaks without each one.
3. Under **What each team has set**, tick **Cannot change this quarter** for AI platform. The plan moves to other teams and its effort rises from 15 to 16. Tick Data partners as well: there is no plan, and the panel names the drill nobody else can fix.
4. Press **Reset sample data**, then **Draft the note to the teams**. Each team reads why its change matters. A label says whether a model or fixed rules wrote it.
5. Set **Promise to the customer** to 15. A different plan keeps it. Set it to 10: no plan can, and the panel offers the shortest promise that works, 10.4 s.

## What it does

| Part | What it does |
|---|---|
| Drill table | Each outside dependency fails once, refuses every call, or stops answering |
| Timeline | Every try, timeout and fallback of one request, and the work nobody waits for any more |
| Smallest plan | The least work that passes every drill, by team |
| What each team has set | Timeouts, tries, request keys and fallbacks, all editable, and what a plan costs without each team |
| Your own design | Paste, open or download a journey as YAML. Mistakes are named with their line |

## How the AI is kept honest

- **The model never decides.** Drills and plans are calculated. The model only writes the reasons in the note, and the exact settings are printed by code under its text.
- **Every number is checked.** A draft with a number that is not in the drill results is thrown away. So is one that skips a team, does not name the service meant, or asks something of a team with no change.
- **It says who wrote it.** If a draft is refused or no model answers within 20 seconds, fixed rules write the note, and the screen gives the reason.
- **A weak fallback model does not count.** Each fallback can carry its evaluation score. Raise **Evaluation floor for fallbacks** above 93 and the smaller model no longer counts as an answer, so the plan changes.

![The same failure with the plan in place](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/cross-team-failure-drill/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  Y[YAML design] --> P[Reader with line numbers]
  P --> E[Drill engine and rules]
  E --> S[Plan search in a web worker]
  E --> T[Timeline]
  S --> N[Note request]
  N --> F[FastAPI: checks and fixed rules]
  F -->|LLM_GATEWAY_URL| M[Language model]
```

Everything left of the note request runs in the browser.

## Stack

| Layer | Choice |
|---|---|
| Screens, engine and search | TypeScript, React 18, Vite, `yaml` |
| Server | Python 3.11, FastAPI, httpx |
| Model | Any OpenAI-compatible address, optional |
| Tests | Vitest, pytest, ruff |

## Run it

Needs Node 22 and Python 3.11.

```bash
cd web && npm ci && npm run build && npm test && cd ..
pip install -e ".[dev]" && pytest -q
export LLM_GATEWAY_URL=...   # optional
python -m uvicorn faildrill.main:app --app-dir src --port 8080
```

The same check runs as a build step. Exit code 1 means a drill failed:

```bash
cd web && npm run drill -- ../docs/journey.yaml --frozen="AI platform"
```

## Technical details

- **Rules:** the customer gets an answer within the promise, one error does not cost the full answer, nothing is ordered twice, retries stay under each rate limit, cost stays under its limit, and timeouts leave a tenth above a slow normal answer.
- **Request keys:** an order is safe from repeats only when every call above it passes the same key and the vendor honours it.
- **Tests:** cases worked out by hand, a second separate simulator that must agree on 1,500 random designs, and an exhaustive search that must find the same least effort on small ones.
- **Effort points:** 1 for a timeout or tries, 2 for a request key, 4 for a fallback, 2 for each team asked.
- **Privacy:** your design stays in your browser. Only the note sends the plan to the server, which stores nothing.
- **Limits:** one dependency fails at a time, everything else runs at its p99, calls already sent run to their end, and every error is retried. Pauses between tries double. At most 16 services and 12 calls. A search that stops early says so. Model calls stop at 60 an hour.
- **Not included:** sign-in, live settings, production traces.
