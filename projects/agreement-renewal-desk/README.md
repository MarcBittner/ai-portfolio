# Agreement Renewal Desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://agreement-renewal-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![Pydantic](https://img.shields.io/badge/Pydantic-E92063?logo=pydantic&logoColor=white)](https://docs.pydantic.dev/)

A software seller looks after customers on separate contracts. Some renew soon and use less than
half of what they bought. This desk puts the most urgent customer first, says what to do next, prices
one agreement in place of several, and shows how far the quarter is from its target.

**Live demo: [agreement-renewal-desk-demo.tanglement.dev](https://agreement-renewal-desk-demo.tanglement.dev)**

All customers, contracts and figures are invented.

![Accounts in order of urgency, with money due, at risk and forecast above them](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/agreement-renewal-desk/docs/main.webp)

## Try it

1. Press **Reset sample data**. The first account is tagged **Rescue renewal**, and **At risk from low adoption** shows $382,000.
2. Click that account's name, then press **Record a rollout wave** three times. The tag becomes **Renew** and the amount at risk falls to $0.
3. Click the account that is now first, tagged **Move to one agreement**. It has three suites that end on three different dates.
4. Set **Term** to **5 years**. One agreement comes to $292,336 a year, or $1,461,680 in total. Today's contracts cost $302,000 a year.
5. Set **Pipeline stage** to **Propose**. **Weighted forecast** rises from $327,100 to $447,900 and the gap shrinks.

## What it does

| Part | What it does |
|---|---|
| Weighted forecast | Four figures at the top: money due within 180 days, money at risk, forecast and gap to target |
| Accounts, most urgent first | Six accounts with the next step, yearly value, share in use and days to renewal |
| Pipeline stage | Puts an account in the forecast, moves it along or takes it out |
| Enterprise Agreement option | One price and one end date, for 3 or 5 years, with a growth figure you set |
| Executive meeting brief | A short note with the account's own numbers, ready to copy |

## Why it is built this way

- **The next step comes from five fixed rules.** They look at the share in use, the days to renewal and the number of end dates, and the first rule that fits gives the advice. Limit: an account shows one step even when two apply. The account with three end dates also renews in 53 days, and its tag does not say so.
- **Idle licences count by what they cost.** The share in use is weighted by the yearly value of each suite, so an idle expensive suite weighs more than an idle cheap one. Limit: a licence is either in use or not. How much a person uses it is not known.
- **The forecast keeps likely money apart from committed money.** Each deal counts for 20, 40, 60 or 90 percent of its yearly value, depending on the stage. Deals at the last stage are also shown on their own. Limit: the percentages are assumptions, and the price of a new agreement does not change the forecast.
- **The meeting brief is filled in from the account.** Its figures come from the same data as the table, through a template. Limit: the wording is fixed. It asks for someone to own a rollout even when 95% is already in use.

![One account with its agreement price and the brief for the meeting](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/agreement-renewal-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Page in the browser] -->|JSON| A[FastAPI app]
  A --> R[rules.py: next step, price, forecast, brief]
  A --> M[Memory: accounts and stages]
  D[data.py: invented accounts] -->|start and reset| M
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11, FastAPI, Pydantic, served by Uvicorn |
| Page | One HTML file with its script inside, no build step |
| Data | Python values in `data.py`, copied to memory, no database |
| Tests | pytest with the FastAPI test client |

## Run it

Needs Python 3.11 or newer. Start in the repository root, then open <http://localhost:8080>.

```bash
cd projects/agreement-renewal-desk
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q
uvicorn renewaldesk.app:app --port 8080
```

## Technical details

- **Rules in numbers:** a renewal is near within 180 days. Use is low under 60% and high from 85%. Three suites with three end dates lead to the advice to combine them.
- **Agreement price:** today's yearly value, plus growth between 0 and 50%, less 8% for three years or 12% for five. The discounts are assumptions, not a vendor's price list.
- **Rollout wave:** the least used suite gains 15 points of its licences, up to the number bought.
- **Date:** the sample is fixed at 4 January 2027, so the days to renewal do not move with the calendar.
- **Privacy:** there is no sign-in. Changes are held in memory, shared by everyone who has the page open, and gone after a restart.
- **Tests:** weighted use, the rescue and one-agreement rules, the price, the forecast, three rollout waves, and refused input.
- **Not included:** import from a sales system, saved history, and real quotes. No language model is called.
