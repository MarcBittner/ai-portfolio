# Which cars leave the yard today, and on which truck?

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://car-hauler-load-planner.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![OR-Tools](https://img.shields.io/badge/OR--Tools-CP--SAT-4285F4)](https://developers.google.com/optimization/cp/cp_solver)

A dispatcher has cars waiting and six car haulers. Nine cars can be light enough in total and still too heavy
for one pair of axles, or stand so that the first dealer's car is stuck. This page plans the loads and says why a
car will not go.

**Live demo: [car-hauler-load-planner.demo.tanglement.ai](https://car-hauler-load-planner.demo.tanglement.ai)**

Made-up yard, cars, dealers, trucks and prices.

![The day's trucks and one truck's load](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/car-hauler-load-planner/docs/screenshot.png)

## Try it

1. Press **Plan today's trucks**. You read: 6 trucks take 46 cars, 4 will be late, and the usual way has 5 late and costs $600 more.
2. Press **Truck 4**. A side view shows nine places, each car in the color and letter of its stop, with the weights under it.
3. Under **One more car has to go today** choose **An electric pickup for Dealer S1** and press **Plan today's trucks**. The answer is no: the rear axles would carry at least 2,800 pounds too much. Leaving out one large SUV promised for Thursday opens it.
4. Press **Approve these loads** and download a load sheet for each truck.

## What it does

| Part | What it does |
|---|---|
| Menu | Adds none or one of three cars |
| First line | Cars taken and late, beside the usual way |
| Side view | Places, weights, who unloads when |
| Approve these loads | Server checks again, then writes one CSV per truck |
| Practice days | This planner against the usual way |

## Why it is built this way

- **"No" is proven.** The search for one truck tries every order with early cuts. The reason comes from running it again with one rule taken away at a time.
- **A second program checks every sum.** `check.py` imports nothing from the planner. Nothing reaches the page unchecked.
- **The day says how good it is.** [OR-Tools CP-SAT](https://developers.google.com/optimization/cp/cp_solver) planned each day beforehand: fewest late days, then most cars, then lowest cost. The page says "No better plan exists" only when proven.
- **The two methods must agree.** On 200 random loads the plain search and CP-SAT give the same fits or does not fit. 24 more were worked out by hand first.
- **No language model.** This question has an exact answer, so an exact method is the right kind of AI for it.

The truck was chosen with pencil sums. Nine family cars go; nine electric SUVs never do.

| Pounds | Empty | Limit | 9 family cars of 3,700 | 9 electric SUVs of 5,600 |
|---|---|---|---|---|
| Front axle | 10,000 | 12,000 | 11,850 | 12,800 |
| Middle axles | 17,500 | 34,000 | 32,115 | 39,620 |
| Rear axles | 15,500 | 34,000 | 32,335 | 40,980 |
| Whole truck | 43,000 | 80,000 | 76,300 | 93,400 |

![A refused car, with the reason and the way out](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/car-hauler-load-planner/docs/detail.png)

**Practice days.** Over all 30: 167 cars late, the usual way 207. On 6 days it was no better. Of 180 loads filled by counting cars, 124 fit in no order. Ten days were put away and run once at the end: 63 late against 78, no better on 1. 27 of the 30 plans are proven best; the rest are the best found in 60 seconds per part.

The usual way takes the oldest promise first, counts each kind as a fixed part of a truck, and obeys every rule. Tuned on ten other days, each part came out at one ninth.

## Who runs it this way

- Software for finished vehicle logistics plans truck loads and routes together, for example [INFORM's load and route optimization](https://www.inform-software.com/en/solutions/vehiclelogistics/load-route-optimization). This demo has no tie to it.
- A [study of car hauler loading](https://doi.org/10.1287/trsc.2022.0373) says planners find feasible loads with simple rules or experience. The usual way here is one such rule.
- Interstate weight limits: [80,000 pounds in all, 34,000 on a tandem axle](https://www.ecfr.gov/current/title-23/chapter-I/subchapter-G/part-658/section-658.17), with a bridge formula on top.
- Drivers: [11 hours of driving within 14 hours on duty](https://www.ecfr.gov/current/title-49/subtitle-B/chapter-III/subchapter-B/part-395/subpart-A/section-395.3), with a 30 minute break after 8 hours of driving.
- Each car is [held at front and rear with at least two tiedowns](https://www.ecfr.gov/current/title-49/subtitle-B/chapter-III/subchapter-B/part-393/subpart-I/section-393.128), a line on the load sheet.

## Architecture

```mermaid
flowchart LR
  T[tools: CP-SAT, beforehand] --> F[(Day plans as JSON)]
  F --> B[board.py]
  B --> S[search.py and ask.py: one truck]
  B --> U[usual.py]
  B --> C[check.py: second program]
  B --> A[FastAPI] --> P[Page, plain JavaScript]
```

## Stack

| Layer | Choice |
|---|---|
| Page | HTML, CSS, plain JavaScript, SVG |
| API | Python 3.11, FastAPI, Uvicorn |
| Data | JSON files |
| Planning | OR-Tools CP-SAT beforehand and in tests; not in the image |
| Tests | pytest, ruff |
| Container | Docker, `python:3.11-slim` |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/car-hauler-load-planner
python3 -m venv .venv
. .venv/bin/activate
pip install -e ".[dev]"
pytest -q
python -m haulplan
```

Then open http://localhost:8080.

## Technical details

- **Privacy:** no sign-in, no typed text. A cookie holds the plan number and menu choice. The server keeps nothing per visitor.
- **Limits:** not calculated: the bridge formula, tire limits, state height and length limits, tilting places. A real truck needs its own table of axle shares from its maker or a scale. "Within the limits checked here" does not mean legal.
- **Data:** all made up, including a road table of miles. No gate system, truck tracking or yard system is connected.
- **Tests:** hand loads, compared searches, traps such as a held car or a stale tab, and the API.
- **Assumptions:** stops run nearest first. Yard loading is a fixed 90 minutes. A car on hold or for a closed dealer stays.
- **Left out:** maps, trucking firms, tracking, a weight editor: the job is one morning's loads.
- **Main choice:** plans made beforehand and a small search live, not a solver in the image, which keeps it small.
- **At ten times the size:** a solver must run each morning on a server, with a time limit the page shows.
- **People's data:** none is held. A real yard would hold driver names and hours, with record keeping and privacy duties.
- **First month in a real yard:** plans would appear beside the dispatcher's own. Nothing would be sent. The differences would be read every Friday.
