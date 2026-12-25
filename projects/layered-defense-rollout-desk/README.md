# Layered defense rollout desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://layered-defense-rollout-desk-demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A company runs old and new systems side by side, and some of them handle card numbers. A
security lead needs to see which protections are missing, which can be added quickly, and
what that changes for a card data audit.

**Live demo: [layered-defense-rollout-desk-demo.tanglement.ai](https://layered-defense-rollout-desk-demo.tanglement.ai)**

The systems, years and numbers are invented.

![A grid of twelve systems against six layers of protection](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/layered-defense-rollout-desk/docs/main.webp)

## Try it

1. Read the grid. Twelve systems are scored on six layers, and layer coverage starts at 38%.
2. Press **Endpoint detection and response**, then **Roll out to every ready system**. Eight systems are ready and one needs a wrapper. Coverage rises to 44%.
3. Press **Micro-segmentation and egress allow-lists**, then **Roll out to every ready system**. The connected-to count falls to 0.
4. Press **Field encryption and tokenization**, then **Roll out** on the Legacy receivables row. It no longer stores card numbers, but it still processes them and stays in scope.
5. Press **Generate brief from the current state** for coverage, scope counts, top risks and each country's privacy rules.

## What it does

| Part | What it does |
|---|---|
| Coverage across layers | Marks each system and layer as none, partial or in place |
| Stand it up quickly: rollout plan | Shows the route and days for systems that still need the control and can take it, and simulates the rollout |
| Where card data puts systems in PCI scope | Sorts systems into in scope, connected-to and out of scope |
| Biggest open risks | Lists up to eight of the highest scored gaps |
| Board brief | Writes short sentences from the current state |

## Why it is built this way

- **A route depends on what the system can take.** Each control has install methods in a set order, and a system gets the first one its features support. The limit: the features are typed in by hand, and a rollout here only changes this model of the system.
- **An open gap with no route says so.** The plan shows that the system needs a wrapper. The limit: the desk does not design the wrapper.
- **Scope follows where card numbers go.** Tokenizing clears storage, not processing or sending. The limit: only systems with payment or financial data are ever marked connected-to, so another system on a flat network reads "segmented".
- **Coverage and scope are recomputed from your rollouts.** The page sends the list and the server works them out again. The limit: the rollout plan's counts stay those of the starting systems, and a reload loses the list.

![The rollout plan for endpoint protection with one system needing a wrapper](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/layered-defense-rollout-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[One web page with the rollout list] --> A[FastAPI app]
  A --> C[Coverage, scope and risk rules]
  D[Sample systems in code] --> C
  C --> B
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11, FastAPI, Pydantic, Uvicorn |
| Page | One static HTML file with no build step |
| Logic | Python |
| Tests | pytest, ruff |

## Run it

Needs Python 3.11 or later.

```bash
./run.sh setup
./run.sh test
./run.sh serve     # http://127.0.0.1:8087
```

## Technical details

- **Risk score:** data sensitivity times layer weight, plus 15% for each extra country, scaled by how much of the layer is missing, times four.
- **Days:** the figure at the top adds route days over the larger gaps, one after another. The plan also shows the longest single route.
- **Scope rules:** any card number stored, processed or sent puts a system in scope. This is a simplification, not a PCI assessment.
- **Data:** no database and no model. Systems, controls and weights are written in `data.py` and `core.py`.
- **Not included:** real scanners, real rollouts and sign-in.
