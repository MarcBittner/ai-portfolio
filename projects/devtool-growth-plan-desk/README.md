# Growth plan desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://devtool-growth-plan-desk.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A young company that sells a security tool to developers has a website but few paying accounts,
and needs to decide where to spend its time next month. This app reads six months of sales channel
data, judges each channel and writes a four week plan.

**Live demo: [devtool-growth-plan-desk.demo.tanglement.ai](https://devtool-growth-plan-desk.demo.tanglement.ai)**

The channels, visits and accounts are invented.

![The channel table with a verdict for each channel](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/devtool-growth-plan-desk/docs/main.webp)

## Try it

1. Press **Load six months of channel data**. The table is sorted by cost per account. The integration marketplace costs $95 an account, paid search $7,380, and paid social has won none.
2. Read the **Weakest step** column. For most channels it is visits to trials. For webinars it is trials to connected repository.
3. Press **Build the plan**. Week 1 fixes tracking, week 2 pauses channels marked cut and names fixes for up to two others, week 3 backs channels marked scale, and week 4 sets a monthly review.
4. Move the slider under the third heading. It compares accounts lost from the cut channels with accounts gained from their hours.
5. Press **Draft summary**. A model writes a short summary, and the page shows the tier the gateway reports. Without a gateway it says so.

## What it does

| Part | What it does |
|---|---|
| Where the accounts came from | Visits, won accounts, cost, payback, visit to trial rate, weakest step and verdict |
| The 30-day plan | Actions for four weeks; weeks 2 and 3 follow the verdicts |
| What if the effort moves? | A slider that moves effort from cut channels to scale channels |
| Summary for the founders | A short model-written note from the channel figures |

## How the AI is kept honest

- **The model does not judge the channels.** Code computes cost per account, the weakest step, the verdict and the plan. The model is used for the summary. Limit: the rules and their thresholds are choices made for this demo.
- **An off-topic summary is hidden.** The reply must share at least three words of four letters or more with the channel figures. Limit: this is a loose test, so a summary with wrong numbers or wrong advice can pass. Check it against the table.
- **The page names the model tier.** The line under the summary shows the reported tier and label, or says that no gateway is set or that it returned an error. Limit: some faults give a vague reason or fail the request.
- **Gains are discounted.** Hours moved to a scale channel earn a quarter of its current accounts per hour. Limit: the quarter is an assumption, not fitted to data, and the spend saved earns nothing.

![The four week plan and the effect of moving effort](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/devtool-growth-plan-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  D[Seeded channel data] --> C[Verdicts, plan, scenario]
  C --> A
  A -.channel figures.-> G[Model gateway]
  G -.summary.-> T[Word overlap check]
  T --> A
```

## Stack

| Layer | Choice |
|---|---|
| Language | Python 3.11 or later |
| Server | FastAPI, run by Uvicorn |
| Page | One HTML file with its script inline |
| Tests | pytest |

## Run it

Needs Python 3.11 or later.

```bash
cd projects/devtool-growth-plan-desk
python3 -m venv .venv
.venv/bin/pip install -e ".[dev]"
.venv/bin/pytest -q
.venv/bin/growth-plan
.venv/bin/uvicorn growth_plan.api:app --port 8080
```

The `growth-plan` command prints the verdicts and the plan. Then open http://localhost:8080. To use a model, set `LLM_GATEWAY_URL` to a gateway that takes chat requests with no key and no model name.

## Technical details

- **Data:** generated from a fixed seed, seven channels over six months, through visit, trial, connected repository, qualified and won.
- **Cost per account:** spend plus hours at $60 an hour, divided by won accounts. Payback is measured against a $6,000 yearly contract.
- **Verdicts:** a channel with fewer than three wins but some is marked fix. Otherwise a channel with a cost is scale at 80% of the middle cost or less (the upper one of two), cut at 160% or more, and fix between. With no wins it is cut if money was spent, else fix.
- **Weakest step:** the step furthest below, in proportion, the best rate that another channel reaches.
- **Privacy:** no database. With a gateway set, **Draft summary** sends the channel figures and a visitor id taken from `X-Forwarded-For` or your address.
- **Not included:** your own data upload, live analytics connections and saved plans.
