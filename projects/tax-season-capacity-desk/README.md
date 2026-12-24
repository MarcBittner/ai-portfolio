# Tax-season capacity desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://tax-season-capacity-desk.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A tax filing service gets much busier before each deadline. This app shows the person running
its systems which limit is reached first, whether the fix can be ready in time, what the plan
needs from the team, and what it costs.

**Live demo: [tax-season-capacity-desk.demo.tanglement.ai](https://tax-season-capacity-desk.demo.tanglement.ai)**

The company, its figures and its incidents are invented.

![Limits in the platform and when traffic reaches them](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/tax-season-capacity-desk/docs/main.webp)

## Try it

1. On **1. Growth and limits**, press **Deadline surge 14%**. The database write limit shows late.
2. Open **2. Six-month plan**. It asks for 194 engineer-weeks against a capacity of 171.6, and lists who to hire.
3. Press **Draft the six-month summary**. The text says whether it is a checked model reply or the built-in one.
4. Open **4. Uptime and Support** and press **Draft the Support note**, with INC-406 already picked.
5. Open **Eval** and press **Run eval**. The gate shows PASS.

## Screens

| Screen | What it does |
|---|---|
| 1. Growth and limits | Months until six limits are reached, and which fixes are late |
| 2. Six-month plan | Work in engineer-weeks, hiring triggers and a drafted summary |
| 3. Vendors and margin | Projected bills, savings levers, margin and a drafted price brief |
| 4. Uptime and Support | 90-day uptime from the incident list, and a drafted Support note |
| Eval | Runs the arithmetic checks and the draft checker without a model |

## How the AI is kept honest

- **Code does the arithmetic.** Small functions compute limits, work, spend and uptime, and a model only drafts text. The limit: the inputs are fixed invented data, and only growth changes the calculated tables.
- **A model reply is checked for citations and numbers.** A reply that fails is replaced by the built-in text. The limit: the words are not checked, and a line break can hide a sentence with no citation.
- **Late means the fix no longer fits.** Months to the limit, minus time to ship and a 1.5 month buffer, is below zero once rounded to one decimal. The limit: growth is assumed to be steady.
- **Overlapping incidents count once.** Where two overlap on one service, the worse impact is used. The limit: each impact share is typed into the data.
- **Hiring triggers follow set rules.** Database work of 30% or more, work over capacity, and too many direct reports each add a role. The limit: a manager is asked for even at zero growth.

![A six-month plan with its hiring triggers](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/tax-season-capacity-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  D[Invented data] --> C[Capacity, plan, vendor and uptime code]
  A --> C
  C --> F[Facts]
  F -->|optional| G[Model gateway]
  G --> V[Citation and number check]
  V --> B
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11, FastAPI, Pydantic, uvicorn |
| Screen | One static HTML page with inline script |
| AI | Optional chat gateway, set by `LLM_GATEWAY_URL` |
| Storage | No database |
| Tests | pytest and an offline evaluation |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/tax-season-capacity-desk
pip install -e ".[dev]"
pytest -q
python -m taxdesk.evaluate
uvicorn taxdesk.api:app --port 8080
```

Then open http://localhost:8080. Set `LLM_GATEWAY_URL` before starting to use a model. Without it, drafts use the built-in text.

## Technical details

- **Growth:** the slider goes from 0 to 30 percent a month. Load on each limit grows at its own rate relative to that.
- **Team assumed:** 11 engineers, 26 weeks and 60 percent of their time for this work.
- **Draft check:** replies over 700 characters are dropped. Numbers written as words are not caught.
- **Privacy:** no sign-in and no typed text. With a gateway set, a draft sends invented facts and a visitor id taken from the request.
- **Known fault:** a gateway reply with empty choices or null text ends in a server error.
- **Evaluation:** its cases were written for this project, so it does not measure model quality.
- **Not included:** reading a real cloud account, bill or incident tool.
