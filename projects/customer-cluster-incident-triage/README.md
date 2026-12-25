# From alert to a checked diagnosis

[![run it locally](https://img.shields.io/badge/run_it-locally-1f6feb)](#run-it)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
![Python 3.11+](https://img.shields.io/badge/Python-3.11+-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)

An on-call engineer looks after separate server clusters for separate customers. When an
alert fires, this app names the cause, the customer environment, the urgency and the next
action, and checks a proposed answer against the evidence.

There is no live demo at present. The customers, alerts and evidence are invented, and
paging is simulated.

![An alert with a verified diagnosis and its runbook](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/customer-cluster-incident-triage/docs/main.webp)

## Try it

Start the app with the commands under Run it, then open http://localhost:8080 in a browser.

1. Press **Run it** on the first case. The diagnosis is a memory limit, urgency p2, with a four-step runbook.
2. Press **Page and open runbook (simulated)**. On a fresh start, a row appears under "Audit".
3. Choose **Terraform plan wants to destroy the database** and press **Run it**. It is p1, and the action is to block the change.
4. Choose **Alert with nothing behind it** and press **Run it**. No change is proposed.
5. Under "Bad proposals", press **Calls a database destroy a low-priority ticket**. It is rejected with the reason.

## What it does

The main page has these parts.

- **Cases:** five sample alerts with their evidence lines.
- **Run it:** for an alert with a fault, the diagnosis from fixed rules, the checks run on it and the runbook.
- **Ask the model first:** on an alert with a fault, a language model proposes too, when a model gateway is set.
- **Bad proposals:** six wrong answers written by hand, to try against the checks.
- **Audit:** recent approvals and rejections.
- **Eval:** the five cases and six wrong answers run through the checks.

## How the AI is kept honest

- **Code works out the answer itself.** Text rules find the fault in the evidence; a proposal must match their cause, environment, urgency, action and cited lines. The rules are four text patterns, so they can miss a fault or match a line that is not one.
- **Cited evidence has to exist.** A proposal citing a line number that is not in the alert is rejected. The proposal's summary is only checked to be short text, so its wording can be wrong.
- **Urgency follows the customer's contract tier.** A planned destroy of a Cloud SQL database is p1. Other faults are p2 for an enterprise environment and p3 for a standard one, from a fixed list of three environments.
- **A rejected model answer is not used.** The page shows why, and the answer from the rules instead.

![A wrong proposal rejected by the checks](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/customer-cluster-incident-triage/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> R[Rules on evidence] --> V[Checks]
  A -.optional.-> G[Model gateway] --> V
  V --> P[Runbook] --> B
  B --> D[Approve or reject] --> U[Audit in memory]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11 or later, FastAPI, Pydantic, Uvicorn |
| Page | One HTML file |
| Model | Optional, through a gateway set with `LLM_GATEWAY_URL` |
| Data | Cases written in the code; runs and audit in memory |
| Tests | pytest |

## Run it

Needs Python 3.11 or later.

```bash
pip install -e '.[dev]'
pytest -q
python -m gate.evaluate
uvicorn gate.api:app --port 8080
```

## Technical details

- **Without a gateway:** on an alert with a fault, "Ask the model first" says no usable model answer and shows the rules' answer.
- **Several faults in one alert:** only the most urgent one is reported.
- **Model replies:** text with no JSON object falls back to the rules. Some replies of the wrong shape, such as a list of objects as evidence, end in a server error.
- **Paging:** nothing is sent. Below p1 the runbook's first step opens a ticket instead of paging.
- **State:** one audit list shared by all visitors. A restart clears it.
- **Evaluation:** `python -m gate.evaluate` exits with 1 if a case or wrong answer gets the wrong result. The cases were written for this project, so it checks the rules, not accuracy on real alerts.
- **Not included:** sign-in, a link to a real cluster or pager, and stored history.
