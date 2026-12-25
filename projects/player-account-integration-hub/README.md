# Player account signup across five services

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://player-account-integration-hub-demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

Opening a betting account means checks by several teams and outside vendors. This app shows
which check stopped a player, how long each took against its limit, and what a new
request would touch before anyone builds it.

**Live demo: [player-account-integration-hub-demo.tanglement.ai](https://player-account-integration-hub-demo.tanglement.ai)**

The players, services and requests are invented, and no message is really sent.

![A signup traced through five services](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/player-account-integration-hub/docs/main.webp)

## Try it

1. Press **Clean signup (PA)**. It is approved. Each service shows its owner, contract version, answer and time.
2. Press **Self-excluded player**. It is denied at the responsible gaming registry, and the welcome message is skipped.
3. Press **Missing field (contract break)**. Identity verification reports a contract error and the signup goes to manual review.
4. Under section 2, press "Product: Make SSN last four optional". The verdict is blocked, because the identity contract requires that field.
5. Press "Risk: Add a second AML vendor check". It needs review, because it adds 55 ms.

## What it does

| Part of the page | What it does |
|---|---|
| Run a signup through the services | Six sample players, each traced through identity, anti money laundering, location, self-exclusion and messaging |
| Check a stakeholder request | Five requests with verdict, added time, contract note and owners to consult |
| Services, owners and contracts | Each service's version, owner, required fields and time limit |

The time limits of the services add up to 360 ms.

## Why it is built this way

- **The first failed check decides.** The other checks still run, so the trace stays complete. The limit: a later denial does not turn a manual review into a denial.
- **A welcome message waits for approval.** The messaging step is skipped once a signup is not approved. The limit: nothing is actually sent.
- **A missing field can send a signup to review.** A service that is called with an empty required field reports a contract error instead of running its rule. When that is the first failure, the signup goes to manual review. The limit: an empty date of birth refuses the request, and a left-out one is given a default.
- **The same player gets the same trace.** Times of the checks that run come from a hash of the player reference. The limit: they are simulated, not measured.
- **A breaking request is blocked before building.** Its contract note marks it as breaking. The limit: the requests and their notes are written by hand.

![A request blocked because it breaks a contract](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/player-account-integration-hub/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> K[Identity] --> M[Money laundering] --> G[Location] --> R[Self-exclusion] --> N[Messaging]
  A --> C[Request catalogue]
```

The services are functions inside the one app.

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11 or newer, FastAPI, Pydantic, Uvicorn |
| Page | One static HTML file with its script inline |
| Data | No database. Services, samples and requests are in the code |
| AI | None |
| Tests | pytest, with ruff for lint |

## Run it

Needs Python 3.11 or newer.

```bash
pip install -e ".[dev]"
pytest -q
uvicorn pah.api:app --port 8080
```

Then open port 8080 on your machine.

## Technical details

- **Rules:** identity passes at age 21 or older, counted against a fixed date. A listed state passes the location check. The self-exclusion and watchlist checks compare against short lists in the code.
- **Matching:** the watchlist match ignores case only, and the self-exclusion reference must match exactly. A near spelling passes.
- **Date of birth:** text that cannot be split into three numbers is refused. Impossible dates such as month 99 are accepted.
- **Verdicts:** a request is "blocked" when its note says it is breaking, "needs review" when it adds more than 40 ms or pushes a service's base time past its limit, and otherwise "ship".
- **Privacy:** there is no sign-in and nothing is stored.
- **Tests:** they cover some sample outcomes, a bad date and some requests.
- **Limits:** no real identity, location or screening vendor is called.
