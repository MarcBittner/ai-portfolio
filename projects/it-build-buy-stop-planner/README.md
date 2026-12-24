# IT build, buy or stop planner

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://it-build-buy-stop-planner-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![SciPy](https://img.shields.io/badge/SciPy-8CAAE6?logo=scipy&logoColor=white)](https://scipy.org/)
[![React](https://img.shields.io/badge/React-20232A?logo=react&logoColor=61DAFB)](https://react.dev/)

For a head of IT in a growing company that handles health records. Every department wants something from the same ten people, and security and audit dates do not move. This tool decides what to build, buy, stop or leave for later, all at once, and shows what each choice pushes out.

**Live demo: [it-build-buy-stop-planner-demo.tanglement.dev](https://it-build-buy-stop-planner-demo.tanglement.dev)**

The company, its team, the requests and all prices are invented.

![The six-month plan: each request with its decision, its months and the reason](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/it-build-buy-stop-planner/docs/screenshot.png)

## Try it

1. Press **A vendor signs its health-data agreement**. The plan stops building the AI summary of medical records and buys it. The hours this frees go to the shared reports, which had no room before.
2. In the table, press **Client portal**. You see what the plan loses if you build it or buy it anyway, which other requests move, and the hours and prices behind each choice.
3. Press **The only security person gives notice**. The fixed dates no longer hold, and new requests wait.
4. Press **Cover the gap with a contractor**. The dates hold again, and the plan is worth less than before.
5. Press **Write the note** for a text you can send to leadership. **Reset sample data** starts again.

## What it does

| Part | What it does |
|---|---|
| Plan | Picks one option and one start month for each request |
| What has changed this week? | Takes news, such as a signed agreement, a leaver or faster hiring, and shows which decisions change |
| Other choices | Forces each other option for one request and plans the rest again |
| Where the team's hours go | Hours needed and hours left, for each skill and month |
| Use your own team and requests | Edit the team, paste a table or choose a CSV file |

## How the AI is kept honest

- **The plan uses no language model.** An exact search compares all choices under the same limits: hours for each skill and month, the budget, fixed dates and what must come first. If it reaches its time limit, the screen says that a better plan may exist.
- **A vendor that has not signed cannot get health records.** An option that shares them cannot start before the agreement month. No amount of value can buy it in.
- **A model may only reword the note.** Code reads its text sentence by sentence. A number that is not in the plan, a missing request, a swapped decision or a wrong month means the text is thrown away. The note made by rules is shown with the reason. The check does not judge tone.
- **Hours that do not exist are not hidden.** When the fixed dates do not fit, the tool puts new requests on hold and shows what is still short, by skill and month. Buying or stopping something else may free a few more hours.
- **The plan is only as good as the estimates.** Hours, prices and hours given back come from you. The tool does not check them.

![What building or buying the client portal would cost the rest of the plan](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/it-build-buy-stop-planner/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  F[Team, requests, news] --> A[FastAPI checks the input]
  A --> S[Exact search in SciPy]
  S --> P[Plan with a reason for each request]
  P --> N[Note made by rules]
  N -->|if set| M[LLM_GATEWAY_URL]
  M --> C{Numbers, decisions and months match?}
  C -->|yes| R[Reworded note]
  C -->|no| N
```

## Stack

| Layer | Choice |
|---|---|
| Planner | Python 3.11, SciPy with its HiGHS solver |
| Server | FastAPI, Pydantic, httpx |
| Screen | TypeScript, React 19, Vite |
| Model | A chat completions address, optional |
| Tests | pytest and Vitest |

## Run it

Needs Docker, or Node 22 and Python 3.11.

```bash
docker build -t it-build-buy-stop-planner .
docker run -p 8080:8080 it-build-buy-stop-planner
```

Tests:

```bash
pip install -e ".[dev]"
pytest -q
cd web
npm ci
npm test
```

## Technical details

- **Worth** is counted over twelve months: staff hours given back, less prices, less the upkeep hours of IT. A request counts only from the month it is live, so a late start is worth less. The team's project hours are a limit and are not priced.
- **Capacity** is each person's hours less daily work. Daily work grows with each new hire and with the size of the company.
- **Limits:** six months of planning, four skills, 40 requests, 60 people. Work is spread evenly over its months. People with the same skill can replace each other.
- **Contractor:** one rate, and at most 130 hours a month for each skill.
- **Privacy:** your changes stay in the browser's local storage. The server gets them to work out the plan and keeps nothing. With a model connected, the note goes to it when you press **Write the note**.
- **Model settings:** `LLM_GATEWAY_URL`, and if needed `LLM_MODEL` and `LLM_API_KEY`. `LLM_DAY_CAP` limits the calls per day.
- **Tests:** expected plans were worked out on paper. Small random lists are also solved by trying every combination, and both answers must agree.
- **Not included:** sign-in, shared plans, links to ticket or HR systems.
