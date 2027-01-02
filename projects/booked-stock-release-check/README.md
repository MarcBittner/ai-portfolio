# Will Saturday's release book the right stock?

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://booked-stock-release-check-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

Whoever signs a release needs to know whether the workshop's reports will still take the right material out of stock. This page books last week's shop floor messages twice, as today and with the release, and compares the stock.

**Live demo: [booked-stock-release-check-demo.tanglement.dev](https://booked-stock-release-check-demo.tanglement.dev)**

Everything is made up: firm, people, items and figures. Dynamics 365 is not connected. A small stand-in books the messages.

![The verdict and the six changes after booking last week again](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/booked-stock-release-check/docs/screenshot.png)

## Try it

1. Press **Book last week again with this release**. The page says **Hold**: change 4 books the wrong amount of oil in 38 of 320 messages, and no message fails.
2. On change 4, press **Show one message**. 42 gallons were used and 42 litres would be booked, so 117 litres of oil that are gone still stand in stock.
3. Under **What happens with change 4**, choose **It stays out** and press the button below it. Four of six may go. Change 6 needs change 4.
4. Choose **Shop floor sends the unit first, then it goes** and press again. All six may go, with the order for Saturday night.

**Show a 4-step tour** walks the same path. **Reset sample data** brings back the first visit.

## Who runs it this way

These public Microsoft pages shaped the design. They could not be opened from the build machine, so what follows was read in search excerpts on 2 January 2027.

- [Shop floor systems and Dynamics 365](https://learn.microsoft.com/en-us/dynamics365/supply-chain/production-control/mes-integration): the two message types, their line lists, an optional unit symbol and the reason codes. The excerpts did not cover the consumption date and operation number fields.
- [Message queues](https://learn.microsoft.com/en-us/dynamics365/supply-chain/message-processor/developer/message-processor-develop): a message can wait until the one it depends on is processed.
- [Breaking changes](https://learn.microsoft.com/en-us/dynamics365/fin-ops-core/dev-itpro/extensibility/breaking-changes): fewer decimals and new constraints can break others.
- [Feature management](https://learn.microsoft.com/en-us/dynamics365/fin-ops-core/fin-ops/get-started/feature-management/feature-management-overview): some features cannot be switched off again.
- [Restoring the database](https://learn.microsoft.com/en-us/dynamics365/fin-ops-core/dev-itpro/database/database-point-in-time-restore): going back in production means long downtime and lost data.
- [Repeating users' tests](https://learn.microsoft.com/en-us/dynamics365/fin-ops-core/dev-itpro/perf-test/rsat/rsat-overview): Microsoft has its own tool for that.

None of these pages says to book last week twice and compare the stock. That is this demo's design.

## What it does

| Part | What it does |
|---|---|
| Verdict | Hold or may go, with the change, the owner and the count of wrong messages |
| Six changes | Says may go, holds, waits, stays out, or tested by hand, each with its way back |
| One message | What was sent, what is booked today, what would be booked, and the JSON |
| Saturday's order | Four steps, so that no message without a unit meets the new rules |
| The count | Four ways of checking on 60 made-up releases |

## Why it is built this way

- **Accepted can still be wrong.** A line without a unit is read in the parts list's unit. That rule is the stand-in's own and was not read in Microsoft's pages. Change 4 passes its own test, which names a unit.
- **Wanted differences are stated first.** Each change says what it means to move: item group, field, from, to or factor. A difference that matches is wanted. Any other is traced by booking again without one change, or without two.
- **Silence is no pass.** A change that alters no journal line of the week is never shown as passed by the replay. It needs a named person's test by hand.
- **The way back follows from the change.** Stored units can be taken back only before the first booking. A switch is turned off. Program code returns with the earlier package.

![One oil message as sent, as booked today and as it would be booked](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/booked-stock-release-check/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  B[Page] --> A[FastAPI]
  A --> P[plan.py: three choices]
  P --> C[check.py: compare]
  C --> S[system.py: stand-in]
  A --> N[count.py] --> G[generator.py]
  N --> C
```

## Stack

| Layer | Choice |
|---|---|
| Page | HTML, CSS and plain JavaScript |
| Service | Python 3.11, FastAPI, Uvicorn |
| Amounts | `decimal`, no floating point |
| Data | Made in code from fixed seeds, no database |
| Tests | pytest, ruff |
| Container | Docker, `python:3.11-slim` |

## Run it

Needs Python 3.11.

```bash
cd projects/booked-stock-release-check
python3 -m venv .venv
. .venv/bin/activate
pip install -e ".[dev]"
pytest
python -m stockcheck
```

Then open http://localhost:8080.

## Technical details

- **Decisions:** code alone decides; no model is asked and none is needed.
- **Count:** half the releases carry a planted fault. The page prints what each way lets through and stops. This page lets through none and stops none in both sets of 60.
- **Read that with care:** one hand wrote the releases and the check. It does not show what real releases look like.
- **Unseen faults:** four per set lie in things last week never sent. The page cannot find them and only asks for a hand test.
- **Hand tests cost time:** the page also asked for one in many good releases. The count shows how many.
- **Rounding:** 0.005 or less per message and item is never a finding.
- **Tests:** they cover a named unit, grease in pounds, a zero amount, a repeated message, and a wanted change that moves too much.
- **Privacy:** no sign-in and nothing stored. The choice is sent with each request.
- **Limits:** one line per message in the made-up week. Environments, packages and error lists are not simulated.
- **Assumption:** the shop floor counts in the parts list's unit of today.
- **Left out:** a calendar, charts, uploads and writing your own change.
- **Main choice:** stated differences. Not taken: a percent tolerance, which would hide a small wrong amount.
- **At ten times the size:** time grows with messages times changes, so the runs would move to a background job.
- **Personal data:** none is held, so no data protection duty arises from this demo. Owner names are made up.
