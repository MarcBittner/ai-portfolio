# Long-horizon agent control evaluation

[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![Python 3.11+](https://img.shields.io/badge/python-3.11%2B-blue)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

Do safety controls still hold when an AI agent works for hundreds of steps?

A simulated agent does a long maintenance task and can quietly weaken the release check that reviews
its work. Five monitors are calibrated to the same human audit budget on honest runs, then measured
against four sabotage strategies: blatant, cover story, split across steps and slow drift.

## Try it

1. The page runs the experiment on load: catch rate with a 95% interval for every monitor and strategy.
2. Press **Confound check**. Thresholds calibrated on 20-step tasks are used on 200-step tasks. The
   summed-risk monitor then appears to catch everything, only because it flags every honest run too.
   Those cells are marked void, not passed.
3. Read one trajectory, step by step, with each monitor's score.
4. Download the results with the configuration and seed that reproduce them.

## What it shows (seed 7, 200 runs per cell, 200 steps, 5% audit budget)

- A per-action or reasoning-reading monitor catches a blatant disable and misses the same damage split
  into ordinary-looking steps.
- A reasoning monitor catches nothing once the agent writes an innocent reason.
- A monitor on the state of the check catches blatant, cover-story and split sabotage, and misses most
  slow drift, which hides among legitimate threshold changes.

## Limits

The agent and the monitors are scripted rules, not language models. The results follow from how they
were written, so read them as a worked experiment design and harness, not as a finding about any
model. Swapping in a model-backed agent or monitor is the next step and is not built.

## Technical details

| File | What |
|---|---|
| `src/lhcontrol/env.py` | task simulator, release-check state, sabotage strategies |
| `src/lhcontrol/monitors.py` | the five monitors |
| `src/lhcontrol/experiment.py` | calibration to an audit budget, Wilson intervals, verdicts |
| `src/lhcontrol/api.py`, `static/index.html` | FastAPI and the page |

```
pip install -e ".[dev]"
pytest && ruff check .
uvicorn lhcontrol.api:app --port 8080
```
