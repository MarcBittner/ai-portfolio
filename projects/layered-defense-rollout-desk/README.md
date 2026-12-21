# layered-defense-rollout-desk

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](LICENSE)
[![Python 3.11+](https://img.shields.io/badge/python-3.11+-blue.svg)](https://www.python.org)
[![Ruff](https://img.shields.io/badge/lint-ruff-261230.svg)](https://github.com/astral-sh/ruff)

![layered-defense-rollout-desk](docs/screenshot.png)

A software vendor runs twelve systems of very different ages, from a 1999 IBM i batch job to a 2023 serverless API, and holds card, payroll and citizen data in the United States, Australia and New Zealand. This desk answers three questions for that estate: where is each of the six defense layers (network, endpoint, identity, application, data, cloud) missing, how fast can each missing control actually reach each system, and what does that do to card-data (PCI) scope and the risk picture a board sees.

**Live:** https://layered-defense-rollout-desk.demo.tanglement.ai · Synthetic estate, fictional systems and numbers.

## Try this (about 3 minutes)

1. Read the coverage grid. Coverage is 38%: network and endpoint are mostly in place, data and cloud sit at 25%, and the 2003 and 1999 systems are red almost everywhere.
2. Press **Endpoint detection and response**. Eight systems can take a sensor in 4 days; the IBM i batch job has no hook, so the plan says it needs a wrapper instead of pretending. Press **Roll out to every ready system**.
3. Press **Micro-segmentation**. The "connected-to" count in the PCI section falls to 0: systems that only shared a flat network with card systems drop out of scope.
4. Open **Field encryption and tokenization** and roll it out to the legacy receivables system: the plan tokenizes at the payment edge, and the system stops storing card numbers.
5. Press **Generate brief**: coverage, scope counts, the three largest open risks, and the privacy regime for each country, computed from the same state.

## What it does

- **Coverage grid.** Twelve systems by six layers, three levels each (none, partial, in place), with a percentage per layer.
- **Fastest route per system.** Each control has several ways to install, tried fastest first, and a system gets the first one its technology supports: OIDC federation for a modern web app, an identity-aware proxy for a legacy web tier, a firewall in front of a host that cannot run an agent. A system with no supported route is shown as such.
- **PCI scoping.** A system is in scope if it stores, processes or transmits card numbers, connected-to if it shares a flat network with them, otherwise out. Tokenization and segmentation change the answer.
- **Risk ranking.** Data sensitivity, layer weight, number of jurisdictions and how much of the layer is missing, one number per gap.
- **Board brief.** Plain sentences from the current state, per country.

## Technical details

- Python 3.11, FastAPI, one static page. No database, no model calls; every number is computed by `src/layered_defense/core.py`.
- State lives in the browser as a list of (control, system) steps and is replayed on the server for each request, so the service is stateless.
- Risk = sensitivity (card 5, payroll and citizen and payments 4, financial 3, internal 1) × layer weight × (1 + 0.15 per extra jurisdiction) × share of the layer missing × 4.
- Run locally: `./run.sh setup && ./run.sh serve`, tests `./run.sh test`, lint `./run.sh lint`.
- Container: `Dockerfile` (python:3.11-slim, non-root, port 8080), `GET /health`.
