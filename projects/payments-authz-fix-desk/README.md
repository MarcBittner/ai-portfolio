# Payments Authorization Fix Desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://payments-authz-fix-desk.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

In payments, one missing permission check can let a person move money that is not theirs. This app sends prepared attacks at a small sample payments service, shows which ones work, and shows the same attacks against a fixed version of the code.

**Live demo: [payments-authz-fix-desk.demo.tanglement.ai](https://payments-authz-fix-desk.demo.tanglement.ai)**

All customers and records are invented. Nothing touches a real system.

![The endpoint table after the attacks ran, before and after the fix](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/payments-authz-fix-desk/docs/main.webp)

## Try it

1. Press **Run the attacks**. Six attacks work on the code as found, and all six are blocked with the fix. Of two look-alike endpoints, one turns out not to be exploitable and one is open on purpose.
2. Press the row `POST /transfers`. You see the code before and after, and a customer sending money from another customer's account, first allowed and then refused.
3. Press **Show the diff**, then **Show a bad draft being caught**. A sample description claiming 40 attacks is rejected, and template text is shown instead.
4. Press **Triage and reproduce** on the sample bug report. An endpoint is picked from the wording, and that endpoint's prepared attack is run.
5. Press **Run the check** on the sample handler. The result is "merge blocked", with rules and line numbers.

## What it does

| Part | What it does |
|---|---|
| Run the attacks | Runs prepared requests on eight endpoints, on both versions of the code |
| Endpoint detail | Shows both handlers and both responses, and lets you send the request as one of six callers |
| The fix, as a diff | Shows the new library `authkit` and the changed handlers |
| Triage a bug bounty report | Looks for the endpoint a report is about and replays it |
| Pull-request check | Parses pasted Python code and does not run it |

## How the AI is kept honest

- **Code decides what is a bug.** An attack counts when the request succeeds on the code as found, and as closed when the fixed code refuses it. The limit: it covers the attacks written for this sample, not other ways in.
- **The model does not decide whether a reported bug is real.** It picks an endpoint name, and the result comes from replaying that endpoint's prepared requests. The limit: the app does not run the request the report describes, so a wrong pick tests the wrong thing.
- **A model's description is screened.** A draft that leaves out `authkit` is dropped, and so is the sample that claims 40 attacks. The limit: the screen is crude and does not check that the sentences are true. "authkit fixes every bug forever" passes.
- **The fix is one library that refuses unlisted actions.** `authkit` holds a table of which roles may do what, and helpers such as a tenant check and a two-person rule. The limit: it does not check amounts. An operator can still send a negative amount.

![A bad description draft rejected, with the template text shown](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/payments-authz-fix-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> E[engine.py: replay and diff]
  E --> S[service: handlers before and after, authkit]
  E --> D[data.py: records, callers, attacks]
  A --> G[guard.py: pull-request check]
  A --> W[gateway.py]
  W -->|LLM_GATEWAY_URL| M[Model gateway]
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11, FastAPI, Pydantic, Uvicorn |
| Page | One static HTML file |
| Data | In the source. Each call gets a fresh copy of the records |
| AI | A chat completions request to a gateway you configure |
| Tests | pytest with the FastAPI test client |

## Run it

Needs Python 3.11 or later. Run these from this project's folder.

```bash
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q
PYTHONPATH=src uvicorn payauthz.api:app --port 8080
```

Open http://localhost:8080. For model answers, set `LLM_GATEWAY_URL` to a gateway that serves `/v1/chat/completions` and picks the model. Without it, the description is template text and a keyword match looks for the report's endpoint.

## Technical details

- **The six bugs:** any internal service can credit an account, an operator can debit another customer's account, a creator can approve their own payout, a viewer can refund, a webhook request can switch off signature checking, and any customer can read a transfer.
- **The check is narrow:** it parses the code and looks for a few shapes. A read by an id first stored in a variable passes. It is not wired into a pipeline here.
- **Comparison:** on this sample, the replay finds six of six bugs. A keyword scan for handlers that never raise `Forbidden` finds two, with two false alarms.
- **Privacy:** there is no sign-in and no database. With a gateway set, a triage report or the bug facts are sent to it.
- **Tests:** they cover replays, the diff, the check, the draft screen and the fallbacks, without a model.
- **Not included:** reading your repository, or generating attacks from your routes.
