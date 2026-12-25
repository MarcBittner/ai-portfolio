# Payment deploy budget gate

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://payment-deploy-budget-gate.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A payment service has a small allowance for failure each month. Once a team has used it up, another release is a risk. This app reads that allowance and pauses, limits or allows the pending release. A second part of the page helps the on-call engineer when errors are already climbing.

**Live demo: [payment-deploy-budget-gate.demo.tanglement.ai](https://payment-deploy-budget-gate.demo.tanglement.ai)**

The services, releases, telemetry and incidents are invented, and production actions are simulated.

![The gate pausing a release, with its four guardrails](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/payment-deploy-budget-gate/docs/main.webp)

## Try it

1. The page opens on a feature release whose budget is spent. It reads PAUSE, with the failed guardrail.
2. Click **Reliability fix, budget spent**. It reads CANARY ONLY. Then click **Rolling update, budget nearly gone**: it is paused until the rollout is staged.
3. Click **Routine release, healthy budget**, which reads SHIP, and press **Explain this to the app team** for a short note.
4. In the on-call desk pick **Authorization errors after a release** and press **Run the investigation**. Try the failover button: it is blocked with the reason. Press the rollback button: it is allowed.
5. Press **Write the postmortem**, then **Run the eval (40 variants)**.

## What it does

| Part | What it does |
|---|---|
| Pending releases | Five sample releases, the budget used, four guardrails and the verdict. |
| On-call desk | Five incidents, error budgets, an investigation, approved actions and a postmortem. |
| Check the checker | Runs the eval on seeded variants of the incidents. |

## How the AI is kept honest

- **The model does not set the verdict.** Release verdicts and the suggested cause come from rules in code. The model writes notes and offers its own cause. Limit: the rules were written for these sample incidents.
- **Release notes and summaries are checked for new digits.** Limit: numbers in words and the reason shown with an investigation are not caught.
- **Actions pass a fixed gate.** A rollback needs the rules to blame a release without an irreversible migration, and a replay is refused if failed requests lack an idempotency key. Limit: the approver name is typed text, not a sign-in.

![The on-call desk after a blocked failover and an approved rollback](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/payment-deploy-budget-gate/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> G[Release guardrails]
  G --> E[Verdict and CI exit code]
  A --> I[Rules investigation]
  I --> T[Action gate]
  T --> L[Hash-chained audit log]
  G -. note .-> M[Model gateway]
  I -. second opinion .-> M
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11, FastAPI, Uvicorn, Pydantic, one HTML page |
| Model | An optional chat-completions gateway |
| Storage | In memory |
| Tests | pytest, and an eval of seeded variants |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/payment-deploy-budget-gate
pip install -e ".[dev]"
pytest -q
python -m deploygate.evaluate
python -m deploygate.deploys spent-feature    # exits 1
uvicorn deploygate.api:app --port 8080        # open http://127.0.0.1:8080
```

Set `LLM_GATEWAY_URL` to a model gateway to get model text. Without it the page says no model answered.

## Technical details

- **Guardrails:** budget not spent (a reliability fix is allowed through), little budget left needs a staged rollout and a way back, and an irreversible change may not roll out in place.
- **Alerts:** burn rates of 14.4x over an hour and 5 minutes, 6x over 6 hours and 30 minutes, and 1x over 3 days and 6 hours.
- **Pipeline:** `deploy/ci-gate.yml` is an example step and is not run here.
- **Infrastructure files:** `deploy/rules.yaml` is generated from the service targets, and a test keeps them in step. A Terraform file and a canary manifest are included and not applied.
- **Privacy:** incident sessions live in memory, up to 200. With a gateway set, facts from the sample incidents and releases are sent to it.
- **Eval limit:** the variants were written alongside the rules, and it checks the cause, the paging decision and blocked actions. It says nothing about real incidents.
