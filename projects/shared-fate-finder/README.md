# Shared Fate Finder

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://shared-fate-finder-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A therapy practice platform runs booking, notes, claims and payouts in one service. When an insurer
answers slowly, patients can no longer book, although booking has nothing to do with insurers. This
tool shows which parts go down together, names the line of code that ties them, and plans the
cheapest way to separate them. It then makes that cut on a small running service and measures
the difference.

**Live demo: [shared-fate-finder-demo.tanglement.dev](https://shared-fate-finder-demo.tanglement.dev)**

The processes and the failures are real. The service and its data are invented.

![The measured grid for one service: a slow insurer takes every part down](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/shared-fate-finder/docs/screenshot.png)

## Try it

1. If the service is already cut into slices, press **Reset sample data** first. Press **Break claims**. In about 20 seconds the Claims row fills from real requests. Each part answers fewer than half of them in time. The card next to the grid names the line that did it.
2. Open **Slice plan** and press **Cut into slices**. The paths move to new processes while the traffic goes on. The big number counts requests that failed during the move.
3. Press **Break claims** again. Now only Claims is red.
4. Open **What the cut does not fix** and press **Run the migration**. Booking stops although the service is cut. Press **Give the migration a time limit**, then **Run the migration** again, and compare the two lists.
5. Open **Check your own code** and press **Read this code**. The example has two faulty lines. Then try your own file or zip.

The **3-minute tour** button walks this path with two more steps.

## Screens

| Screen | What it does |
|---|---|
| Why these and not those? | Each route of the last break: what it needs, and how many requests were in time |
| Slice plan | The best three groupings, their score, and routing rules for AWS that were written but not applied |
| What the cut does not fix | A migration that queues behind a long report, with and without a time limit |
| What the cut costs | The same rush on one part, before and after the cut |
| Shared fate in the code | What the scan predicts, and the findings with their call chains |
| Check your own code | The same scan and plan for your file or zip |

## Why it is built this way

- **Both layouts have the same totals.** Before and after the cut there are 4 processes and 20 database connections behind the same router. A test counts them from outside the app. While paths move, there is one more process.
- **Prediction and measurement stay apart.** The scan reads code and the lab sends requests. A box gets its colour from requests alone, and is marked where the scan was wrong by 25 points or more. The lab is one machine and does not stand for a cloud.
- **The scan says what it could not follow.** It does not run the code, so a function chosen at run time is a gap. Gaps are listed, with the share of calls that were followed. Libraries it does not know are named.
- **A build check accepts old findings.** `sharedfate scan app/ --baseline sharedfate.json --fail-on new` fails when a change adds a finding. It sees only what the scan can follow.

![A migration stops Booking after the cut, until it gets a time limit](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/shared-fate-finder/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  B[Browser] --> A[FastAPI: page, scan, plan]
  A -->|orders| L[Load generator]
  L -->|about 66 requests a second| R[Path router]
  R --> W[4 processes of the sample service]
  W --> P[(PostgreSQL)]
  W --> O[5 small outside servers with a slow switch]
  A -->|uploaded code, as text| U[Reader process with time and memory limits]
```

## Stack

| Part | Choice |
|---|---|
| Server | Python 3.11, FastAPI, uvicorn |
| Sample service | FastAPI, SQLAlchemy, PostgreSQL |
| Scan and plan | The `ast` module and Erlang C, without other libraries |
| Page | React 18, TypeScript, Vite |

## Run it

```sh
docker build -t shared-fate-finder .
docker run --memory 512m -p 8080:8080 shared-fate-finder
```

Open `http://localhost:8080`. The build check needs only Python:

```sh
pip install -e .
sharedfate scan src/sharedfate/sample/clinic
```

It lists 7 findings and exits with 1, because no baseline accepts them yet.

## Technical details

- **Scan:** `src/sharedfate/scan` follows each route through dependencies and project functions, in statement order. It lists middleware and mounted apps, but does not read them.
- **Plan:** `src/sharedfate/plan.py` scores each grouping of up to nine areas, and uses a greedy search above that.
- **Lab:** `src/sharedfate/lab` loads the code once and forks its processes. Times count from when a request was due. After 5 minutes without a visitor the lab goes back to one service.
- **Uploads:** a separate process reads them in memory. They are not stored, imported or run.
- **Tests:** 26 scanner cases, the plan against a brute-force search, hostile uploads, each fault before and after the cut on the running lab, ten cuts under load with no failed request, a killed process, and memory below 480 MB.
- **Not included:** other frameworks, Kubernetes and autoscaling.

More: [design review](docs/DESIGN.md), [reviewer questions](docs/QUESTIONS.md) and [claims with their evidence](docs/claims.md).
