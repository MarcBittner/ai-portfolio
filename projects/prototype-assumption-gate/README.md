# Release gate for a scientist's assumptions

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://prototype-assumption-gate.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![Pydantic](https://img.shields.io/badge/Pydantic-E92063)](https://docs.pydantic.dev/)

A scientist writes a first version of a calculation. Engineers rewrite it to run as a
service, and the rewrite can pass the usual test while losing what made the science right.
This app writes the scientist's assumptions down as checks that block the release.

**Live demo: [prototype-assumption-gate.demo.tanglement.ai](https://prototype-assumption-gate.demo.tanglement.ai)**

The teams, scientists and milestones are invented.

![The squad board showing rewrites that pass the usual test but break an assumption](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/prototype-assumption-gate/docs/main.webp)

## Try it

1. Read the **Squad board**. The six rewrites pass under **Rewrites: usual test**, and three of them show a broken check under **Rewrites: assumptions**.
2. In the orbit panel, with **Rewrite 1: higher-order solver** selected, press **Promote to production**. The answer is "Blocked", with the energy check named.
3. Press **Rewrite 2: reuse the force**, then **Promote to production**. The answer is "Shipped", and a line appears under **Release records**.
4. Press **Heat diffusion solver** on the board. The bigger step keeps total heat right and still breaks two checks, one for going colder than the start.
5. Press **Reset records** to start again.

## What it does

| Part | What it does |
|---|---|
| Squad board | Three problems, the result of each rewrite, and what has shipped |
| Check | Under the board: each check, who wrote it, the measured value, the limit and the result |
| Release records | Fingerprints of what shipped |

The three problems are an orbit integrator, a heat solver and a radioactive decay count run across workers.

## Why it is built this way

- **The assumption is code, with its reason beside it.** The engineer's test and the physicist's checks run on the same rewrite. The limit: a check guards what it measures, so an unwritten assumption goes unguarded.
- **The server decides what can ship.** A request from a script for a broken rewrite gets the same refusal as the button. The limit: there is no sign-in, so anyone can promote a passing rewrite or reset the records.
- **A release record holds three fingerprints.** They cover the solver function, the check limits and the results. The limit: changes to helper code or to how a check measures are not in the first two.
- **No language model decides.** The checks are arithmetic with fixed seeds. The limit: the limits themselves are a person's judgement.

![The heat solver with a bigger step, showing two broken checks](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/prototype-assumption-gate/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser] --> A[FastAPI app]
  A --> G[Gate: runs each check]
  G --> P[Prototype and rewrite solvers]
  G --> D{All checks hold?}
  D -->|yes| R[(Release records in memory)]
  D -->|no| X[Blocked, checks named]
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11, FastAPI, Pydantic, Uvicorn |
| Numerics | Python standard library |
| Screen | One HTML page with its own script |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/prototype-assumption-gate
pip install -e ".[dev]"
pytest
uvicorn promogate.api:app --port 8080
```

Then open http://localhost:8080.

## Technical details

- **Solvers:** velocity Verlet and Runge-Kutta 4 for the orbit, explicit and implicit finite differences for heat, and a seeded Monte Carlo for decay.
- **Checks:** results are computed when first asked for and then cached. A prototype is the reference and cannot be released.
- **Records:** one per problem, the latest passing promotion. They are kept in memory and shared by visitors.
- **Privacy:** there is nothing to type in and no code upload.
- **Not included:** sign-in, a database, a release pipeline and running a visitor's own solver.
