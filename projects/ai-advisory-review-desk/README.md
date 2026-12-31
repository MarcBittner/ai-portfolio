# Which AI use cases paid back this month, and what to build next

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://ai-advisory-review-desk.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11+](https://img.shields.io/badge/Python-3.11+-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

Someone advising several regulated clients on AI has to show each month what was used, what it
returned against the estimate, what is being paid for and left unused, and what comes next.
This app does that for one client at a time.

**Live demo: [ai-advisory-review-desk.demo.tanglement.ai](https://ai-advisory-review-desk.demo.tanglement.ai)**

All clients, figures and usage reports are made up. No AI model runs and no platform is connected.

## Try it

Press **Guided tour**, or:

1. Pick a client, edit a line of the usage report and press **Run the review**.
2. Tick a missing control on a blocked backlog item and watch it move into the quarter.
3. Copy the note for the executive sponsor.

## The rules

| Verdict | When |
|---|---|
| Retire | under 25% of seats active and under 40% of estimated hours |
| Fix | under 50% of seats active or under 70% of estimated hours |
| Expand | at least 80% of seats active and the estimate met |
| Keep | neither of the above |

Backlog estimates are scaled down by the client's ratio of hours saved to hours estimated (never
up). Score is net monthly value, times readiness out of 5, divided by complexity. Work is planned
in score order within the build days given. Every use case needs a policy sign-off; confidential
and regulated data also need data protection and logging; an agent that acts also needs its own
identity and a person approving each action.

## Run it

```
pip install -e ".[dev]"
pytest
PYTHONPATH=src uvicorn advisory.api:app --port 8080
```

## Not in it

No sign-in, no storage, no connection to any vendor's usage reporting, and no real licence prices.
