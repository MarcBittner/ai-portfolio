# Can this data-center pod take more load?

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://pod-capacity-planner.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![NumPy](https://img.shields.io/badge/NumPy-013243?logo=numpy&logoColor=white)](https://numpy.org/)

A data-center operator wants to plug in more servers and needs to know whether the power
and cooling can take it. This app estimates one pod of twelve racks from patchy sensor
readings, says yes or no, and carries out the change one checked step at a time.

**Live demo: [pod-capacity-planner.demo.tanglement.ai](https://pod-capacity-planner.demo.tanglement.ai)**

The pod, its readings and its faults are invented and simulated.

![The answer card beside the racks and their temperatures](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/pod-capacity-planner/docs/main.webp)

## Try it

1. The page opens with **Add load (kW)** at 24, **Where** on "Either row" and **Must survive one CRAH failure** ticked. The answer is yes, with a plan and its risks. A CRAH is a cooling unit.
2. Press **Run plan**. Each step is checked, acted on and verified, and the run completes.
3. Set **What happens during the change** to "CRAH 2 fan degrades" and press **Run plan**. A rack reads hotter than predicted and the run rolls back.
4. Set **Where** to "Row B only" and **Add load (kW)** to 30, then press **Ask**. The answer is no, because the row's power feed is full.
5. Press **Train and compare** and wait a few seconds. A table compares a learned cooling policy with two simple rules.

## What it does

| Part of the page | What it does |
|---|---|
| Question | Load to add, which row, and whether to survive a lost cooling unit |
| Answer | Yes or no, usable headroom, placement, steps and risks, or what stops it |
| Run the plan with the agent | A logged run, with an optional cooling fault or missing blanking panel |
| Pod today | Load and temperature per rack, with an error band |
| Reinforcement learning | A day of cooling control, scored against two simple rules |

No language model is used. The "agent" is a search and a set of checks written in code.

## Why it is built this way

- **Temperature limits use the pessimistic estimate.** A rack's estimate plus two standard errors is compared with the limit. The limit: the error bars come from a simple fitted model.
- **A rack without a sensor gets a wider band.** It borrows from similar sensored racks, with extra uncertainty. The limit: the check after each step reads only sensored racks.
- **A surprising reading stops the run.** A sensor more than 1.5 °C above prediction, or above 27 °C, returns it to the load before that step, with full fans and the coldest air. The limit: load from earlier steps stays, and a reading below prediction passes.
- **The policy learns on the model.** Moves the model calls unsafe are removed, and the result is scored on the simulator. The limit: if no move is safe, the coolest one is taken.

![A rollback after the cooling fault](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/pod-capacity-planner/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  T[Simulated sensor history] --> M[Thermal model per rack]
  M --> S[Search for placement and cooling settings]
  S --> X[Checked, step by step run]
  F[Simulated facility] --> X
  M --> Q[Q-learning] --> F
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11 or newer, FastAPI, Pydantic, Uvicorn |
| Model and learning | NumPy: Bayesian linear regression and tabular Q-learning |
| Page | One static HTML file with its script inline |
| Data | No database. The pod is defined in the code |
| Tests | pytest, with ruff for lint |

## Run it

Needs Python 3.11 or newer.

```bash
pip install -e ".[dev]"
pytest -q
python -m podcap
```

Then open port 8080 on your machine.

## Technical details

- **Limits checked:** rack inlet 27 °C, 22 kW per rack, 104 kW per row feed, 200 kW battery backup, and cooling capacity. With one cooling unit lost the inlet limit checked is 32 °C.
- **Requests:** the added load must be above 0 and at most 120 kW.
- **Learning:** 96 steps of 15 minutes. Weights on the page trade energy cost, thermal margin and equipment wear.
- **Privacy:** there is no sign-in and questions are not stored.
- **Limits:** no real facility is connected, there is no fluid simulation, and questions cannot be typed as text.
- **Tests:** they cover model accuracy, error bands, the limits of feasible plans, both faults, the policy against both rules and some web routes.
