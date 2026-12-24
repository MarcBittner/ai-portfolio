# Red-Team Build Order Desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://redteam-build-order-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![React 18](https://img.shields.io/badge/React-18-149ECA?logo=react&logoColor=white)](https://react.dev/)

A team that tests AI models for safety has a few engineers, many tools people want, and reports with fixed dates.
This app works out which tool to build first so that the most reports go out on time, and shows what each choice costs.

**Live demo: [redteam-build-order-desk-demo.tanglement.dev](https://redteam-build-order-desk-demo.tanglement.dev)**

All partners, tools and numbers are invented.

![The best build order and the reports it keeps](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/redteam-build-order-desk/docs/screenshot.png)

## Try it

1. Open the page. The queue as asked starts with the attack agent, and only 1 of 5 **reports on time**. Most scenarios wait for expert reviewers.
2. Press **Find the best order**. The severity grader goes first and 4 of 5 reports hold. The price: the Corvane report is late, with 135 of 150 scenarios.
3. Press **Agree** 135 scenarios on that row. All 5 reports now hold.
4. Further down, open **Count it from a double-read file**. Press **Load sample file**, **Count misses**, then **Use these counts in the plan**. The grader missed 4 of 60 severe cases, so it leaves the plan. A new build goes first, and 3 of 5 reports hold.
5. Press **Write the note** for a Monday note. **Reset sample data** starts over.

## What it does

| Part | What it does |
|---|---|
| Verdict | Reports on time, this week's work, the price, and how much overrun the plan survives |
| Reports promised to partners | Edit scope, date and **Must hold**. A late report shows its limit and any way out |
| Build order | Engineers per week, what each tool saves, what its prototype costs until then, and a reason |
| Where attack scenarios wait | The queue before each of four steps, week by week |
| Grader check | Turns double-read results into a yes, a no, or the reviewer hours still needed |
| People and hours | See the hours lost to prototypes. **If you could add one thing** plans again with one more engineer or more hours |
| Use your own plan | Show, change and apply the plan as YAML |

## How the AI is kept honest

- **A grader must earn its hours.** It saves reviewer time only when the 95% upper bound on its miss rate for severe cases is at or under the bar. One miss in 80 is not enough for a 5% bar. Limit: the test treats cases as independent, and variants of one attack are not.
- **Proof is not free.** The missing double reads take up to half of the reviewers' week in the plan. Limit: it assumes that misses go on at the rate seen so far.
- **Advice comes from runs, not from a model.** A reason comes from a second simulation with one build removed or put first, or from the grader check. Limit: it is only as good as the averages you enter.
- **A model only words the note.** Code compares reports, statuses and numbers with the plan. A draft that disagrees is thrown away and fixed rules write the note. The screen says which. Limit: code does not judge the wording, so it adds the true status to each line.

![The grader check that changes the plan](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/redteam-build-order-desk/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  B[React page, holds the plan] -->|plan and order| A[FastAPI]
  A --> V[Plan checks]
  V --> S[Search over build orders]
  S --> W[Week-by-week simulation]
  T[Grader evidence test] --> W
  W --> R[Reasons and ways out]
  R --> N[Monday note]
  N -->|optional| G[OpenAI-compatible gateway]
  R --> B
  N --> B
```

## Stack

| Layer | Choice |
|---|---|
| Back end | Python 3.11, FastAPI, Pydantic, PyYAML, httpx |
| Front end | TypeScript, React 18, Vite |
| Data | None stored. The plan lives in the browser tab |
| Tests | pytest, Vitest, Ruff |

## Run it

Needs Python 3.11 and Node 22.

```bash
cd web && npm ci && npm run build && npm test
cd ..
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q
python -m uvicorn buildorder.main:app --port 8080
```

Then open port 8080. Optional: `LLM_GATEWAY_URL`, a model gateway without a key, and `LLM_MODEL`, a model name.

## Technical details

- **Goal of the search:** reports marked **Must hold** first, then the number on time, then the share of scenarios done by their dates, then the least engineering.
- **Simulation:** engineers work down the list, each build up to its crew size. The earliest date is served first, and a late report goes to the back. Cyber and autonomy runs wait until the isolated sandbox is live. Prototypes cost their owners hours until they are hardened.
- **Search limit:** it stops after 6,000 outcomes and says so. The sample needs 3,972.
- **Tests:** simulation cases were worked out by hand. One compares the search with trying every order.
- **Privacy:** each visitor has their own plan. The server writes none to disk, but keeps recent plans in memory to answer faster. A note sends report names and figures to the gateway if one is set.
- **Limits:** averages, not a forecast with random delays. At most 8 reports, 8 builds and 20 weeks.
- **Not included:** sign-in, links to a tracker, real attack content and model tests.
