# Rank technology requests and plan what fits in the quarter

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://commerce-tech-request-desk.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)](https://www.sqlite.org/)

An online shop gets technology requests from many teams and cannot do them all at once.
This app scores each request, suggests what to do with it, and shows
what fits in the time available.

**Live demo: [commerce-tech-request-desk.demo.tanglement.ai](https://commerce-tech-request-desk.demo.tanglement.ai)**

The shop, the requests and the money figures are invented. No model is called. Visitors share one list.

![The ranked request queue](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/commerce-tech-request-desk/docs/main.webp)

## Try it

1. Press **Reset demo**. Under "Request queue", the checkout bug and the warehouse sync come first.
2. Under **Plan the quarter** keep 60 days and press **Build the plan**. Under **Deferred**, the loyalty module shows "needs 45 days, 5 left".
3. Move the slider to 160 and press **Build the plan**. The loyalty module is now scheduled.
4. Under **Add a request**, press **Submit request** with the filled-in form. The new request is routed to automate.
5. Change **Effort (days)** to 30 and submit again. This one is routed to buy.

## What it does

| Part | What it does |
|---|---|
| Request queue | Lists requests by score, with the reasons and the suggested route |
| Plan the quarter | Puts requests into dated slots and lists what was deferred |
| Add a request | Takes a new request and scores and routes it at once |

## Why it is built this way

- **Score and route come from written rules.** The score is a value figure divided by the square root of the effort, so more effort does not raise it. The limit: it trusts the numbers the requester typed, and rounding to one decimal can make close requests tie.
- **A quarter of the capacity is held back.** The plan fills only 75% of the days given. The limit: dates run one item after another, five working days to seven calendar days, with no holidays.
- **A deferred request is listed with a reason.** The reason gives the days needed and the days left at that point. The days left are rounded, so the two numbers can look equal. The limit: a smaller request lower in the list can still be scheduled.
- **Compliance and outage work is routed to build.** That rule runs before the ones for buying or automating. The limit: a request marked as a question is routed to answer first.

![A plan with deferred requests and their reasons](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/commerce-tech-request-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI]
  A --> S[Store] --> D[SQLite in memory]
  S --> R[Score and route rules]
  A --> P[Quarter plan]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11, FastAPI, Pydantic |
| Data | SQLite in memory, written in plain SQL |
| Page | One static HTML file, no build step |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer and a shell.

```bash
./run.sh setup
./run.sh test
./run.sh serve
```

Then open http://127.0.0.1:8041 in a browser.

## Technical details

- **Value:** yearly revenue at risk plus yearly savings, divided by 10,000, plus customers divided by 500, plus 40 for a compliance duty and 25 for outage risk.
- **Routes:** build, buy, automate, human or answer. Questions go to answer, and compliance or outage work goes to build. Of the rest, repeatable work over 10 days goes to buy. Shorter repeatable work that needs little judgment goes to automate.
- **Plan:** questions are left out. Requests routed to buy or automate still take engineering days.
- **Capacity:** the slider runs from 20 to 200 days. The API accepts 5 to 400.
- **Data:** 12 requests at the start. Sent one at a time, new ones are refused once 60 are listed.
- **API:** `GET /api/requests`, `POST /api/requests`, `GET /api/requests/{rid}`, `GET /api/areas`, `GET /api/plan`, `POST /api/reset` and `GET /health`.
- **Not included:** sign-in, editing or deleting a request, holidays, more than one plan.
