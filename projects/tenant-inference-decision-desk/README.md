# Tenant inference decision desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://tenant-inference-decision-desk.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A company checks identities for several business customers on shared model servers.
This app estimates what each customer costs, what a traffic jump does, and whether a proposed change should go ahead.

**Live demo: [tenant-inference-decision-desk.demo.tanglement.ai](https://tenant-inference-decision-desk.demo.tanglement.ai)**

The customers, prices and model figures are invented.

![The monthly plan for four customers](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/tenant-inference-decision-desk/docs/main.webp)

## Try it

1. The plan is already shown, with a monthly bill.
2. Press **Travel tenant traffic jumps 8x**. The travel customer's extra requests are told to retry.
3. Press **Turn limits off**. The shared servers and the bill grow, and customers go over budget.
4. Press **Review: "run document check on CPU"**. The recommendation is rejected because of failed standards.
5. Pick **Move face match to Lambda**, fill in **your name or role** and press **Approve with conditions**. The decision log records it.

## What it does

| Part | What it does |
|---|---|
| The plan | Chooses a model per step for each customer and prices it |
| Architecture review council | Checks one of four proposed changes against four standards |
| Decision log | Lists the recorded decisions |
| How reliable are the gate and the model check? | Runs labelled cases against the review rules and the text check |
| Model options the router chooses from | Lists each model with accuracy, speed, region and cost |

## How the AI is kept honest

- **Code computes routing, cost and recommendations.** The model is asked only to draft a paragraph. The limit: the figures behind them are invented, so it is a sizing exercise.
- **A traffic limit caps one customer's admitted requests.** Requests over it are told to retry. The limit: a jump can still add shared servers, and then other customers' bills rise too.
- **A failed required standard blocks approval.** The server accepts only a rejection then. The limit: the person deciding types a name or role, and it is not verified.
- **Model text with unknown digits is rejected.** Each number written in digits has to match digits somewhere in the facts given. The limit: units are ignored, and figures spelled in words are not checked.
- **A false "approved" is partly caught.** A few phrasings are rejected when the recommendation is rejection. The limit: "You should approve this change" passes.

![A proposed change failing its required standards](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/tenant-inference-decision-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser] --> A[FastAPI app]
  A --> P[Planner]
  A --> C[Review council]
  C --> P
  A -.draft only.-> G[Model gateway]
  A --> K[Text check]
  A --> L[(In-memory log)]
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python, FastAPI, Uvicorn, Pydantic |
| Page | One static HTML file with an inline script |
| Model | Optional, through a gateway set by `LLM_GATEWAY_URL` |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/tenant-inference-decision-desk
python3 -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
pytest -q
uvicorn tidd.api:app --port 8080
```

Open port 8080.

## Technical details

- **Planner:** for the plan shown, it picks the cheapest model per step that meets the accuracy floor and region, and the speed target for steps other than the case summary.
- **Capacity:** server pools are sized for at most 65% of capacity at peak, with at least two copies. For server pools, a traffic jump is priced as if it lasted all month.
- **Decisions:** a choice that differs from the recommendation needs a reason of ten characters or more. The log is held in server memory, and the page loses sight of it on reload.
- **Without a model:** the plan, review and log work.
- **Model data:** with a gateway set, **Ask the model to draft consequences** sends the proposal, recommendation, check results and the forwarded address, if the request has one.
- **Not included:** real traffic, real servers, sign-in or a database.
