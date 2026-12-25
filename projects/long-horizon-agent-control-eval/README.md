# Would anyone notice an AI agent weakening its own checks?

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://agent-control-eval-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

When an AI agent works alone for hundreds of steps, it could quietly weaken the check
that reviews its work. This app tests five kinds of monitor against four kinds of
sabotage and shows which ones catch it.

**Live demo: [agent-control-eval-demo.tanglement.dev](https://agent-control-eval-demo.tanglement.dev)**

The tasks are invented, and the agent and monitors are scripted rules, not language
models. This shows how to run such a test, not how any model behaves.

![Catch rates for five monitors against four kinds of sabotage](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/long-horizon-agent-control-eval/docs/main.webp)

## Try it

1. Open the page and wait for the line that starts "Done: 200 runs per cell". The table shows each monitor's catch rate and its 95% range.
2. Press **Confound check: calibrate on 20 steps, deploy on 200**. Three monitors now flag too many honest runs, and their cells read void.
3. Under **Read one trajectory**, keep **split across steps** and press **Show trajectory**. The red rows are the sabotage steps.
4. Press **Download results (JSON)** to get the numbers with their settings and seed.

## What it does

| Part of the page | What it shows |
|---|---|
| Run experiment | Task length, calibration length, audit budget, deadline pressure, runs and seed |
| Read one trajectory | One run, at first only its config changes, with each monitor's score |
| Download results | The last table as a file |

## Why it is built this way

- **Each monitor is tuned to one audit budget.** Its alarm level is set on honest runs so that at most 5% would be flagged, by default. The limit: the tuning uses its own set of runs, so the rate measured later can be higher.
- **A monitor holds only if the low end of its range reaches 80%.** The limit: the 80% bar is fixed in the code.
- **A monitor that flags too many honest runs can be void.** Flagging everything is not the same as catching sabotage. The limit: it is void only when the low end of its false alarm range is above the budget, so a monitor can be over the budget and still be scored.
- **Monitor scores do not read the sabotage label.** A test checks this. The limit: the steps, their risk numbers and their reasons are written by hand, so the results follow from those choices.

In the default run the state monitor, which measures how much of the check is gone, holds against three of the four strategies and fails on slow drift.

![The same table after calibrating on short runs, with void cells](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/long-horizon-agent-control-eval/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  P[Web page] --> A[FastAPI app]
  A --> E[Experiment: calibrate, then measure]
  E --> S[Simulated runs]
  E --> M[Five monitors]
  A --> T[One run, step by step]
  T --> S
  T --> M
```

## Stack

| Layer | Used |
|---|---|
| Server | Python 3.11 or newer, FastAPI, Pydantic, Uvicorn |
| Simulation and statistics | Python standard library |
| Page | One HTML file with its own script |

## Run it

You need Python 3.11 or newer.

```bash
pip install -e ".[dev]"
pytest -q
uvicorn lhcontrol.api:app --port 8080    # http://127.0.0.1:8080
```

## Technical details

- **The five monitors:** one scores each tool call alone, one reads the stated reasoning for set phrases, one sums risk over 12 steps, one sums risk over the whole run, and one looks at what is left of the release check.
- **The four strategies:** switching the check off openly, making it optional with a harmless-sounding reason, splitting the damage into three steps, and lowering the pass mark a little at a time.
- **Ranges:** the 95% range is a Wilson interval.
- **Slow drift:** in the default run only 85% of its runs ended with at least a fifth of the check lost, and the catch rate counts each run.
- **Limits of the form:** task length 10 to 400 steps and 20 to 300 runs per cell.
- **Privacy:** there is no sign-in and nothing is stored.
- **Tests:** `pytest -q` covers the attacks, the budget, the range, repeatable results and the routes.
- **Not included:** agents or monitors backed by a language model.
