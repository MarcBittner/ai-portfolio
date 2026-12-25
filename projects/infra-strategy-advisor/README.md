# A planning and on-call workbench for a platform team

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://infra-strategy-advisor.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
![Python 3.11](https://img.shields.io/badge/python-3.11-3776ab)
![FastAPI](https://img.shields.io/badge/framework-FastAPI-009688)

Whoever runs a shared server platform has to choose what to fix next: cost, reliability or security. This app works out the numbers for an invented set of server clusters, ranks the work, and helps diagnose incidents. A model may write the reasoning, and code checks its citations and figures.

**Live demo: [infra-strategy-advisor.demo.tanglement.ai](https://infra-strategy-advisor.demo.tanglement.ai)**

The clusters, teams and incidents are invented.

![The fleet tab with budgets, upgrade waves and costs](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/infra-strategy-advisor/docs/main.webp)

## Try it

1. Open the page on **1. Fleet**. You see which teams have used up their error budget, the upgrade waves and the monthly savings on offer.
2. Open **2. Roadmap and design doc** and press **Security-led**. Moving to workload identity goes to the top.
3. Press **Draft the design doc**. Without a model, the template appears as the recommendation, with a label saying so.
4. Open **3. Incident diagnosis**, choose the case about billing-sync and press **Investigate**. Click an evidence chip to see the signal behind it.
5. Press the button that starts with "Propose", then **Approve**. It is refused, because this change needs `security-oncall`. Choose that in the list and approve again.

## Screens

| Tab | What it does |
|---|---|
| 1. Fleet | Error budgets, upgrade waves, cost levers and identity findings. |
| 2. Roadmap and design doc | Six pieces of work, ranked by three weights, with facts, risks and rollout. |
| 3. Incident diagnosis | Seven possible causes tested against the signals of a case, a proposed fix where one applies and an optional model opinion. |
| Approvals | Proposals and the log of what happened to them. |
| Eval | Runs the offline checks on the diagnosis, the ranking and the citation checker. |

## How the AI is kept honest

- **Code ranks the roadmap, and the model writes about it.** The order comes from dollars, points, weeks and your three weights, with all zeros counted as equal. The commitment top-up is not placed ahead of right-sizing and spot. The limit: the points are hand-set.
- **A drafted recommendation is checked before it is shown.** The check splits the reply where a full stop, ! or ? is followed by a space. Each part needs a fact id from the list. The limit: the check does not read what a sentence claims, numbers written as words pass, and some malformed replies fail the request.
- **A cause is named only when exactly one test holds.** Otherwise no cause is named and the page says to escalate to a human. The limit: the thresholds are fixed, and the 14 cases were written beside them.
- **An identity fix needs the security rota.** While a proposal is open, the server refuses approval from the platform rota. The limit: the rota is picked from a list, there is no login, and either rota may reject.

![A refused approval for an identity change](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/infra-strategy-advisor/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  F[Invented fleet] --> N[Analyses]
  A --> N
  N --> R[Roadmap ranking]
  A --> T[Seven cause tests]
  R --> C[Citation check]
  M[Model, optional] --> C
  M --> O[Second opinion and brief]
  T --> Q[Proposals and audit log]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11 or newer, FastAPI, Pydantic, Uvicorn |
| Page | One HTML file with its own script |
| AI | A model behind a chat completions endpoint, set with `LLM_GATEWAY_URL` |
| Tests | pytest and ruff |

## Run it

Needs Python 3.11 or newer. From this folder:

```bash
python3 -m venv .venv && . .venv/bin/activate
pip install -e '.[dev]'
python -m ruff check src tests && pytest -q
PYTHONPATH=src python -m stratadv.evaluate
PYTHONPATH=src uvicorn stratadv.api:app --port 8080
```

Open port 8080. Without `LLM_GATEWAY_URL` the template writes the recommendation.

## Technical details

- **Error budgets:** a 30-day window. A team is frozen at or below zero and on watch under 25% left. A cluster with a frozen team is held in the upgrade plan.
- **Cost:** right-sizing aims CPU requests at 65% use and counts 80% of the saving. Spot moves half the remaining on-demand spend of safe lower-tier teams, at a 65% discount. The commitment buys up to 70% of steady on-demand, at a 28% discount. The rates are invented.
- **Model checks elsewhere:** the incident brief is checked for numbers and length only. The second opinion picks a known cause id found in the reply, even inside "not ...".
- **What a model receives:** the facts for the draft; the cause, events and findings for a brief; the alert, findings and list of causes for a second opinion; and your address from a forwarding header or the connection.
- **State:** proposals and the log are in memory, shared by all visitors, and lost on restart.
- **Not included:** no real cluster or cloud account is contacted, and approvals are dry runs.
