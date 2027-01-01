# One change is late: which releases move

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://late-change-release-calendar-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![openpyxl](https://img.shields.io/badge/openpyxl-217346)](https://openpyxl.readthedocs.io/)

Six teams plan six releases (new versions going live) and share one test system. When one change is late, the release manager has to know which dates move and what to tell each client. This page plans all six again and writes the messages.

**Live demo: [late-change-release-calendar-demo.tanglement.dev](https://late-change-release-calendar-demo.tanglement.dev)**

All teams, clients, releases, contracts and dates are made up.

![Six releases with two collisions, and the new dates](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/late-change-release-calendar/docs/screenshot.png)

## Try it

1. Press **Plan the calendar again**. With the change **two weeks late** you read: two releases move, four stay, no contract date is missed, and one may not go live yet.
2. Tap **Claims 7.2**. The red line shows why it is a no-go (may not go live): 3 hours to install, 1 to check and 4 to go back is 8 hours, and the night has 6. It also says until which day that can change.
3. Tap **Eligibility 8.0**. The message to its client gives the old night, Thu Feb 4, and the new one, Thu Feb 25, and that client's own freeze week. Press **Copy the message**. Nothing is sent.
4. Choose **four weeks late** and press **Plan the calendar again**. No calendar now keeps every contract date. The page names the one missed, by 6 days, and leaves it to a person.

**Show me around (4 stops)** walks through the same. **Reset sample data** brings back the first visit.

## What it does

| Part | What it does |
|---|---|
| Calendar as booked | Marks in words where two releases want the test system, or one would test before the change it waits for is live |
| New calendar | Old and new night, the reason, and go, no-go, live or not yet due |
| Go check | Six items, each with its source field. An item whose day has not come is never red |
| Client message | Approved sentences only, for releases that move |
| Download as an Excel file | Calendar, decisions with owner and day, messages |

## Why it is built this way

- **All six are looked at together.** Every order on the test system that respects the waiting is tried, at most 720, each on the earliest allowed days. The best one has the fewest days over contract dates, then fewest releases moved, then fewest days moved.
- **Earliest loses nothing.** A later start can only push a later test end or night, and no rule rewards a later date. A test also tries later starts and nights on small calendars.
- **Dates are not free.** Each client has its own night, freezes and holidays. Hours are counted in America/New_York, so the night the clock jumps is one hour short.
- **A near date changes nothing.** A way back (undoing the release) that does not fit its night stays a no-go.
- **A second checker judges the result.** `checker.py` imports nothing from the planner and has its own date rules.

![The way back that does not fit its night](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/late-change-release-calendar/docs/detail.png)

## When the simple way is enough

The comparison is a manager who sees each collision on a shared calendar and settles them one by one, nearer contract date first. 300 made-up calendars from one seed:

| Kind, 75 each | Same dates | Contract days missed, this / one by one | Releases moved, this / one by one | No date missed, this / one by one |
|---|---|---|---|---|
| No collision | 75 | 147 / 147 | 18 / 18 | 67 / 67 |
| Test system only | 46 | 336 / 406 | 78 / 110 | 48 / 47 |
| Waiting only | 58 | 1267 / 1323 | 148 / 165 | 22 / 21 |
| Both at once | 37 | 1246 / 1330 | 165 / 203 | 20 / 18 |

The gain in calendars with no date missed is small. The page says when both ways agree.

## Who runs it this way

These were read as web search excerpts; the pages could not be opened where this was built. The page does not claim to meet any of their rules.

- [ServiceNow community](https://www.servicenow.com/community/itsm-blog/conflict-checking-when-scheduling-a-change-request/ba-p/2374348): conflict checks use configuration items, planned dates, and blackout and maintenance windows.
- [CloudBees release calendar](https://docs.cloudbees.com/docs/cloudbees-cd/latest/releases/release-environment-calendar): releases, environment reservations and blackouts in one view.
- [US government go-live guide](https://ussm.gsa.gov/4.16/): define go or no-go criteria first, and plan for a no-go.
- [Medicaid system certification](https://cmsgov.github.io/CMCS-DSG-DSS-Certification/SMC%20Process/Development/): a state gives the go-live date, acceptance test timing, go or no-go criteria and decision date.
- [Job shop problem](https://developers.google.com/optimization/scheduling/job_shop): the textbook form, an order that must hold and a machine that takes one task at a time.

## Architecture

```mermaid
flowchart LR
  F[Jira and ServiceNow CSV, settings] --> M[model.py]
  M --> P[planner.py: every order]
  P --> R[report.py: go check, messages]
  C[checker.py: tests and the 300] -. judges .-> P
  R --> A[FastAPI]
  A --> B[Plain JavaScript page]
  A --> X[excel.py]
```

## Stack

| Layer | Choice |
|---|---|
| Page | HTML, CSS, plain JavaScript |
| API | Python 3.11, FastAPI, Uvicorn |
| Files | CSV in, openpyxl out |
| Tests | pytest, ruff |

No database, no model, no key, no outside call while it runs.

## Run it

Needs Python 3.11.

```bash
cd projects/late-change-release-calendar
python3 -m venv .venv
. .venv/bin/activate
pip install -e ".[dev]"
pytest
python -m relcal
```

Then open http://localhost:8080.

## Technical details

- **Privacy:** the only thing a visitor sends is the number of weeks. Nothing is stored.
- **Limits:** one test system, six releases, one late change. Planning 720 orders took 0.04 s on the build machine.
- **Data:** "today" is fixed at Mon Jan 11 2027. `python -m relcal.generator` rebuilds the 300 figures.
- **Assumptions:** the exports carry these columns. Some Jira versions leave inward links out of CSV. The six columns starting `u_` are our additions.
- **Left out:** effort against estimate, capacity, a risk list and monthly reports, because a calendar with a go or no-go answer is the first duty.
- **Main choice:** try every order, so nothing is estimated. A solver was not needed; twenty releases would need one.
- **At ten times the size:** a solver, and a list in place of the drawing.
- **People's data:** none is held. Real exports carry staff names and would need to stay on the owner's systems; the legal duties are not worked out here.
