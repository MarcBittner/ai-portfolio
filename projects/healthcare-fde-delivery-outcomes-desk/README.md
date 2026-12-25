# Healthcare delivery and outcomes desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://healthcare-fde-delivery-outcomes-desk-demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A director runs engineering teams that install an AI product at hospitals, insurers and
research companies. This page shows which teams will miss their go-live week, what still
blocks each launch, and which customers are not getting the result they were promised.

**Live demo: [healthcare-fde-delivery-outcomes-desk-demo.tanglement.ai](https://healthcare-fde-delivery-outcomes-desk-demo.tanglement.ai)**

The teams, customers and figures are all invented.

![The four teams with forecast week against go-live week](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/healthcare-fde-delivery-outcomes-desk/docs/main.webp)

## Try it

1. On **1. Teams and regions**, read the last column. The harbor team is forecast for week 16 against a go-live of week 14.
2. Press **Suggest a move**. The card says to move 1 engineer from ridgeline to harbor, and total late weeks drop from 2 to 1.
3. Press **Try an unsafe move instead: 2 from meridian to harbor**. It is refused, because meridian would slip to week 15 against a go-live of week 12.
4. Press **2. Delivery plan and sign-off**. The harbor plan shows its critical path, and three sign-off items are open. Choose alpine in the **Team** list to see a team that is ready.
5. Press **3. Customer outcomes**. The harbor customer is marked high retention risk, with three reasons.

## Screens

| Screen | What it does |
|---|---|
| Teams and regions | Each team's engineers, peak need, forecast and go-live week, plus a suggested move |
| Delivery plan and sign-off | One team's tasks on a week chart, the critical path and the go-live checklist |
| Customer outcomes | One business measure for each customer, its progress, NPS score and retention risk |

## Why it is built this way

- **Forecasts come from plain arithmetic.** The plan length is the longest chain of dependent tasks. A team with at least one engineer, but fewer than its busiest week needs, is stretched in proportion. Each spare engineer, up to two, takes one week off. The limit: these are planning assumptions, not a scheduler that assigns people to tasks.
- **A move is refused if it makes the lending team miss its date.** The lender must keep at least one engineer. It must not slip past its go-live week, or, if already late, slip any further. The limit: moves are only tried on paper. The portfolio does not change, and the check looks at the lender.
- **Ready means four checks pass.** Message pass rate of at least 99%, architecture review held, forecast inside the go-live week, and customer sign-off. The limit: the pass rate, review and sign-off are fixed values in the data. No messages are validated.
- **Retention risk comes with its reasons.** An NPS under 30 or, after rounding, less than 25% of the target reached is a reason. Lateness adds a reason when one of those is already there. Two or more reasons mean high risk. The limit: the thresholds are fixed in code.

![A suggested move, and below it an unsafe move being refused](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/healthcare-fde-delivery-outcomes-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> D[domain.py rules]
  D --> F[data.py fixed portfolio]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python, FastAPI, Pydantic, Uvicorn |
| Screen | One static HTML page with an inline script |
| Data | Python dictionaries in the code, no database |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer. From this folder:

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -e '.[dev]'
uvicorn fdedesk.api:app --port 8000
```

Then open http://localhost:8000. To run the tests, use `pytest -q`. One test fails today: it expects the ridgeline team to be exactly on time, while the code forecasts it two weeks early.

## Technical details

- **Privacy:** there is no sign-in. The app keeps no visitor data, and a tried move is computed and then thrown away.
- **Data:** four teams in three regions, each with its task list, engineer count, go-live week and customer measure. It is all in `data.py`.
- **Rules:** `domain.py` holds the schedule, the critical path, peak need, the forecast, the checklist, outcome progress, retention risk and the move search.
- **Move search:** tries moving one engineer between each pair of teams and keeps the accepted move that removes the most late weeks.
- **Data endpoints:** `/api/portfolio`, `/api/team/{team}`, `/api/outcomes`, `/api/move` and `/api/suggest`.
- **No model:** no AI model is called. The answers are fixed rules over fixed data.
- **Limits:** one task list for each team, whole weeks in the plan, and no holidays or skills.
- **Not included:** editing the data, saving a move, sign-in.
