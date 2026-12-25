# A weekly driver roster for a delivery depot

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://driver-shift-annealing-planner-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A delivery depot has to fill its driver shifts each week without breaking days off, rest or agreed hours.
This app writes those rules in the form a quantum annealer accepts, solves it on an ordinary processor, and
shows the result beside a hand-filled roster and an exact solver.

**Live demo: [driver-shift-annealing-planner-demo.tanglement.dev](https://driver-shift-annealing-planner-demo.tanglement.dev)**

The drivers and shifts are invented. No quantum hardware is used.

![This week's roster compared three ways](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/driver-shift-annealing-planner/docs/main.webp)

## Try it

1. Open the page and wait for **This week's result for the customer**. Annealing and the exact optimum break none.
2. Under **Customer requirements**, tick the Thu off box for Driver 1 and press **Solve roster**. The new roster has Driver 1 off on Thursday.
3. Set **Penalty strength** to 0.25 and press **Solve roster**. No read is legal and the annealing card reports an unfilled shift.
4. Press **Sweep penalty strength**. A table shows the legal reads at seven strengths.
5. Set **Penalty strength** back to 2 and press **Check fit on annealer hardware graph**. You see the qubits needed and the longest chain.

## What it does

| Part | What it does |
|---|---|
| This week's result for the customer | Rule breaks and unwanted shifts for the hand, annealing and exact rosters, where one was found |
| Annealing roster | The best read as a week grid, with unwanted shifts in orange |
| Customer requirements | Hours, preference and days off per driver, drivers needed per shift and a rest rule |
| Model and sampler | Sets penalty strength, reads and sweeps |
| Tune and check | Sweeps the penalty, tests the hardware fit and downloads an LP file |

## Why it is built this way

- **A day off is left out of the model.** There is no variable for a shift on a driver's day off, so the sampler cannot choose it. Limit: a read can still break other rules.
- **Reads are judged by the rules, not by energy.** Plain code counts the breaks in each read, and the roster shown has the fewest, then the fewest unwanted shifts. Limit: the shown roster can still break a rule, and the card says which.
- **An exact solver runs beside the sampler.** HiGHS solves the same rules as a 0/1 linear program when some driver has a workable shift. Limit: it stops after 10 seconds, so for a harder case its roster may not be the best one.
- **The model can be taken elsewhere.** The button writes the linear program as an LP file. Limit: rules with no workable shift are left out of the file, and with every driver off all week the download fails.
- **Hardware fit is checked, not assumed.** The app searches for a place for the model on a Pegasus P16 graph. Limit: one search with a fixed seed, and nothing is sent to a quantum computer.

![The penalty sweep and the hardware fit](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/driver-shift-annealing-planner/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> H[Hand fill]
  A --> Q[Binary quadratic model] --> S[Simulated annealing]
  A --> L[Linear program] --> E[HiGHS]
  Q --> M[Hardware graph fit]
  H --> R[Rule check]
  S --> R
  E --> R
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11 or newer, FastAPI, Uvicorn, Pydantic |
| Annealing | dimod, dwave-samplers, minorminer, dwave-graphs |
| Exact | HiGHS through SciPy, NumPy |
| Page | One HTML file with an inline script |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/driver-shift-annealing-planner
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q
uvicorn shiftplan.app:app --port 8080
```

## Technical details

- **Model:** one yes or no variable per driver and workable shift, plus slack variables where the weekly hours rule needs them. Slack variables need qubits too.
- **Hand fill:** the first free driver takes each shift in week order. It ignores minimum hours.
- **Limits:** up to 12 drivers over six days, 300 reads and 2000 sweeps. One solve runs at a time.
- **Rest rule:** it links days within the week only, not one week to the next.
- **Privacy:** there is no sign-in, and the app writes no roster to disk.
- **Tests:** they cover a legal default roster, days off, a weak penalty, impossible demand, the LP file and bad input. One checks that the optimum pays no penalty in the quadratic form.
- **Not included:** no cloud solver, no saved rosters.
