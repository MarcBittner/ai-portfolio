# Program replan desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://program-replan-desk.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

Someone running a large software rollout has to answer fast when the client is late with
something: which release moves, what it costs and what the client must decide. This app works
that out for a phone company moving to a new order system and drafts the weekly note.

**Live demo: [program-replan-desk.demo.tanglement.ai](https://program-replan-desk.demo.tanglement.ai)**

The company, plan, rates and fee are invented.

![Release dates, cost at completion and three options](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/program-replan-desk/docs/main.webp)

## Try it

1. Open the page. **Client billing API sandbox is late by** starts at "10 working days", and Release 2 reads 4 days late.
2. Under **Decision for the client product owner**, press **Choose** beside "Narrow Release 2". Release 2 reads on time, and the optional work moves to R3 in the release plan.
3. Under **Is the release ready?**, tick the four boxes for Release 2. It reads "Ready to decide: go".
4. Press **Copy update** to take the client note, which records the decision.
5. Set the delay to "15 working days". No option keeps the date, and the least late one is marked "Recommended".

## What it does

| Part | What it does |
|---|---|
| Release cards | Forecast and target date for two releases, and the estimated cost at completion with margin |
| Decision table | Three options: keep the plan or move the date, narrow Release 2, or add a test environment |
| Release plan | Tasks by workstream, with role, dates, a timeline and what each waits on |
| Is the release ready? | Four launch checks for each release and a verdict |
| Client update | A short note built from the current figures, with a copy button |

## Why it is built this way

- **Dates are calculated from the plan.** A task starts when its inputs, a person with the role and, for testing, an environment are free. Limit: it is one pass in a fixed priority order, not the best possible schedule.
- **Each option carries its money.** The table shows cost at completion and margin beside the date. Limit: deferred work stays in the cost, because it still has to be done.
- **The recommendation is a stated rule.** Keep the plan if it is on time. Otherwise take the on-time option with the best margin, otherwise the least late. Limit: it weighs date and margin, not what users lose.
- **Ready needs a date and ticks.** A release reads ready when its forecast meets the target and its four boxes are ticked. Limit: a tick is someone's word, and the app does not check it.

![The release plan after narrowing Release 2](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/program-replan-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  D[Tasks, people, rates in code] --> S[Scheduler]
  W[Delay and chosen option] --> S
  S --> R[Release forecasts]
  S --> M[Cost and margin]
  R --> O[Options and recommendation]
  M --> O
  C[Ticked checks] --> V[Readiness verdict]
  R --> V
  O --> U[Client note]
  V --> U
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11 or later, FastAPI |
| Page | One HTML file with its own script |
| Data | In the code, with no database |
| Tests | pytest |

## Run it

Needs Python 3.11 or later.

```bash
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest
uvicorn replan.api:app --port 8080
```

Then open http://localhost:8080.

## Technical details

- **Cost at completion:** money already spent, plus task days at a day rate for each role, plus a weekly program team cost, plus the second environment if chosen.
- **Second environment:** usable from the fifteenth working day, with a one-off cost.
- **State:** the server keeps none. The delay, option and ticks travel with each request.
- **API:** `/api/plan` and `/docs`. A delay outside 0 to 40 working days is refused.
- **Privacy:** there is no sign-in and nothing is saved.
- **Tests:** dependency and capacity limits, the delay, the recommendation rule, the readiness verdict and the HTTP limits.
- **Not included:** editing tasks, saving decisions and links to an issue tracker.
