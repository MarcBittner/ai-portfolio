# Virtual Phone Fleet Capacity Lab

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://virtual-phone-fleet-capacity-lab.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11+](https://img.shields.io/badge/Python-3.11%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A team running virtual phones needs to know when it will run out of machines,
in time to reserve more. This app load-tests a fleet plan in a simulator, shows which pool
of phones or workspaces breaks first, and prices the fix.

**Live demo: [virtual-phone-fleet-capacity-lab.demo.tanglement.ai](https://virtual-phone-fleet-capacity-lab.demo.tanglement.ai)**

The fleet, the prices and the traffic are all invented.

![Load test of the default plan during a sudden rise in sign-ins](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/virtual-phone-fleet-capacity-lab/docs/main.webp)

## Try it

1. Open the page. The **Agency onboarding** situation has already run on the default plan. Sign-ins rise to 3.5 times normal for 40 minutes, and all three pools miss the target.
2. Set "east hosts" to 16, "west hosts" to 20 and "ai hosts" to 40, then press **Run load test**. All three pools now pass, and the fleet costs $73.6 an hour instead of $27.3.
3. Open **2 Capacity model**. At 25% growth a month, two pools are marked late: their hosts should already have been ordered. Move the growth slider to see the dates change.
4. Open **3 Planner (model)** and press **Propose a plan**. A search in code finds a cheaper passing plan: $60.3 an hour.
5. Press **Write the memo**. With the settings above you get three numbered lines, each tagged with the finding it came from.

## Screens

| Screen | What it does |
|---|---|
| 1 Load test | Four situations, five plan settings, and a result row for each pool with waits, rejections and a queue chart, and one fleet cost |
| 2 Capacity model | When each pool runs short at your growth rate, if within 3 years, the order date, and a formula compared with the simulator |
| 3 Planner (model) | A plan from a code search or a shared model, and a short memo of any findings |

## Why it is built this way

- **The simulator grades the model's plan.** A plan from the shared model is run through the same simulator as yours, so its waits and cost come from code. A host count outside 1 to 60 is refused. A missing setting takes the default.
- **A model memo line needs a finding tag.** A model memo with an untagged line is dropped for the code memo. The check does not read the words.
- **A formula sits next to the simulator.** A standard queueing formula (Erlang C) says how many hosts each pool needs. At normal and double load the simulator needs the same number or one more. The formula ignores start-up and recycling.
- **The same plan gives the same result.** Traffic is drawn from a fixed random seed for each pool and situation. One run is not a range of outcomes.

![A plan proposed and graded on the planner screen](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/virtual-phone-fleet-capacity-lab/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> S[Simulator]
  A --> C[Formula, plan search, findings]
  C --> S
  A -.optional.-> G[Shared model gateway]
  G --> V[Bounds check and memo check] --> A
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11 or newer, FastAPI, Uvicorn |
| Page | One static HTML file with a plain script |
| Model | An optional gateway with an OpenAI-style chat address |
| Tests | pytest, and an offline evaluation script |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/virtual-phone-fleet-capacity-lab
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q
./run.sh eval    # exits 1 if a check fails
./run.sh serve   # http://localhost:8133
```

Set `LLM_GATEWAY_URL` to turn on the shared model. Without it, that choice is greyed out.

## Technical details

- **Pools:** East virtual phones on bare-metal hosts, 8 sessions a host, 8 weeks to get more. West virtual phones on cloud VMs, 6 a host, 1 week. AI workspaces on GPU hosts, 2 a host, 8 weeks.
- **Target:** 95% of started sessions wait 30 seconds or less, and at most 1% of sessions are rejected or time out. A waiting session is timed out after 120 seconds when a slot frees up and it is still queued.
- **Simulator:** 90 minutes of arrivals, session lengths that vary widely, a warm pool of started slots, and a queue with a size limit.
- **Plan search:** tries five warm pool sizes, and for each takes the fewest hosts that pass per pool from a starting guess. It keeps the cheapest passing result. It does not try every combination.
- **Privacy:** the app has no sign-in and no database. The request's forwarded or network address goes to the gateway for rate limiting.
- **Limits:** a model reply containing a value that is not a finite number can fail the request. Prices, traffic and lead times are fixed in `sim.py`.
- **Not included:** no real phones or cloud account.
