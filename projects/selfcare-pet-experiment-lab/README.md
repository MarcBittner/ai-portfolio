# Self-care pet experiment lab

[![run it locally](https://img.shields.io/badge/run_it-locally-1f6feb)](#run-it)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A team building a self-care app around a virtual pet has to decide what to build and what to
release. This small lab ranks ideas, reads out an A/B test and ends each one with a written
call.

There is no live demo at present; run it locally with the commands below. The ideas, users and results are invented.

![The experiment table with a call for each test](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/selfcare-pet-experiment-lab/docs/main.webp)

## Try it

1. Look at the idea backlog. Six ideas are ranked, each with a cheap way to test it first.
2. Look at the experiment table. At 2000 users per arm the reminder tone test says Keep running, the quest count test says Stop and the mood card says Hold.
3. Drag the **Users per arm** slider to the right. The reminder tone turns to Ship and the breathing test to Drop.
4. Press **Assign** to see which variant a user id gets in each test.
5. Press **Check in**, then **Send the last event again**. The pet gains energy once.

## What it does

| Part | What it shows |
|---|---|
| Idea backlog | Impact times confidence divided by effort, and a first test for each |
| Experiments and launch calls | Rates, lift, p value, guardrail and the call |
| Launch checklist | The six items for the reminder tone test |
| Assign a user | A variant for each of the four tests |
| Play a quest | Check in, breathing or gratitude, adding pet energy up to 100 |

## Why it is built this way

- **The call follows written rules.** A significantly worse guardrail gives Stop, then an open checklist gives Hold, then too few users gives Keep running, then a lift that is large enough and significant gives Ship. Anything else gives Drop. The limit: the thresholds are fixed in code.
- **Assignment needs no database.** The variant comes from a hash of the test name and user id. The limit: the split is fixed at half and half.
- **The same input gives the same numbers.** Results are simulated from a seeded random generator. The limit: they say nothing about real users.
- **A repeated event is counted once.** A second event with the same id is marked as a duplicate. The limit: ids are compared across all users, and are forgotten on restart.

![A pet quest where the repeated event is ignored](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/selfcare-pet-experiment-lab/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  P[Single HTML page] --> A[FastAPI routes]
  D[Sample ideas and experiments] --> E[Assignment, readout, ranking, pets]
  A --> E
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11 or newer, FastAPI, pydantic, uvicorn |
| Page | One static HTML file |
| State | Pets and event ids in memory |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/selfcare-pet-experiment-lab
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q
uvicorn pet_lab.api:app --port 8000
```

Then open http://localhost:8000 in a browser.

## Technical details

- **Test:** a two-proportion z-test with a normal approximation.
- **Sample size:** from the usual two-sided 5 percent significance and 80 percent power, using each test's control rate and smallest lift of interest.
- **Guardrail:** worse means a higher bad rate with a p value below 0.05.
- **API routes:** versioned under `/api/v1`, with generated documentation at `/docs`.
- **Not included:** sign-in, a mobile app, real analytics or a database. No model is used.
