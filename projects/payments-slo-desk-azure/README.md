# Payments SLO desk on Azure

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://payments-slo-desk-azure.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/python-3.11%2B-blue)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

When card payments fail, the person on call has to find out why and what is safe to do. This desk shows how fast each service is using up its error budget, asks a model for a
second opinion, and checks a proposed fix before it runs.

**Live demo: [payments-slo-desk-azure.demo.tanglement.ai](https://payments-slo-desk-azure.demo.tanglement.ai)**

All services, telemetry and incidents are invented, and every production action is simulated.

![The desk with an incident open and its error budgets](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/payments-slo-desk-azure/docs/main.webp)

## Try it

1. The page opens on "Authorization errors after a release". The card-authorization service shows a page alert and the other three are quiet.
2. Press **Run the investigation**. You see the rules verdict, "bad release", with the evidence lines it used highlighted.
3. Press **Route authorizations to processor-b**. It is blocked, because the first processor is healthy. Then press **Roll the Azure Container Apps revision back to the previous image**. The simulated result shows the short burn rate down and the alert quiet.
4. Press **Write the postmortem** to get a summary, a timeline, follow-ups, the audit log and a table of controls.
5. Pick **Capture failures under a sales spike**, run the investigation again and press **Replay the failed requests**. It is blocked, and the reason says how many requests have no idempotency key.

## What it does

| Part of the page | What it does |
|---|---|
| Pick an incident | Five prepared incidents: a bad release, a processor fault, a full database pool, a short blip and an unexplained error |
| SLOs and error budget | Burn rate, budget left and alert state for four payment services, with a chart of the affected one |
| Investigate | A rules verdict with its evidence, and a model's answer beside it |
| Act | A box for an approver's name, with no sign-in, and a button for each action |
| Postmortem and control evidence | A written report, the audit log, and SOC 2 and PCI DSS control rows with the log entries behind them, where there are any |
| Check the checker | Runs the rules and gate over 40 seeded variants |

## How the AI is kept honest

- **Code picks the verdict that the gate uses.** The rules read the burn rates and the evidence, and the gate checks an action against that result. The gate reads the rules verdict, not the model's answer. The limit: the rules were written for these prepared incidents.
- **The model's evidence is checked.** A reply in plain prose, or one citing only E99 when the page has no E99 is marked rejected on the page. The one-line reason the model gives is not checked.
- **The model's summary gets a number check.** The check compares strings of digits: words, reformatted numbers and a right number in the wrong place can pass.
- **A replay is blocked when failed requests lack an idempotency key.** The count comes from the sample data, not from a payment system.
- **The audit log is a hash chain.** Each entry holds a hash of the one before, and the page checks the chain when it writes the postmortem. An entry edited without redoing its hash fails the check. The hashes use no key, so recomputed hashes or a dropped last entry pass.

![The postmortem with its audit log and control table](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/payments-slo-desk-azure/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> S[Seeded telemetry and burn rates]
  A --> R[Rules verdict]
  A -.->|optional| M[Model gateway]
  A --> G[Action gate]
  G --> L[Audit log and postmortem]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11 or newer, FastAPI, Pydantic, Uvicorn |
| Page | One static HTML file with its script inline |
| Model | An optional chat completions gateway, set by `LLM_GATEWAY_URL` |
| Storage | Incident sessions in memory, no database |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer and Git.

```bash
git clone --depth 1 https://github.com/MarcBittner/ai-portfolio.git
cd ai-portfolio/projects/payments-slo-desk-azure
python3 -m venv .venv && source .venv/bin/activate
pip install -e '.[dev]'
pytest -q
python -m paydesk.evaluate
uvicorn paydesk.api:app --port 8080
```

Then open http://localhost:8080. Without `LLM_GATEWAY_URL` the desk runs on the rules alone and says so.

## Technical details

- **Rules file:** `deploy/rules.yaml` holds the burn alerts as Prometheus rules. It expects a counter named `payments_requests_total`.
- **Budget figure:** the data covers three days. The rest of the 30-day window is assumed to burn at a fifth of the allowed rate.
- **The score:** the variants were written alongside the rules, so a pass says nothing about real incidents.
- **Limits:** incident sessions live in memory, and the oldest are dropped after 200.
- **Not included:** no call to Azure, a payment processor or a paging system. The control table is an illustration and not an audit opinion.
