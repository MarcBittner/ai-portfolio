# Single-tenant change control

[![run it locally](https://img.shields.io/badge/run_it-locally-1f6feb)](#run-it)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![Pydantic](https://img.shields.io/badge/Pydantic-E92063?logo=pydantic&logoColor=white)](https://docs.pydantic.dev/)

When each customer has their own instance of a product, a settings change becomes a ticket, and a
careless one can break an isolation or location promise. This app takes the request in plain
English, turns it into typed changes and checks them against rules before anything is applied.

This app has no live demo; run it on your own machine. All tenants, networks and endpoints are invented, and rollouts are simulated.

![A request blocked by the isolation checks](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/single-tenant-change-control/docs/main.webp)

## Try it

Start the app with the commands under Run it and open the page.

1. The routine request is already filled in. Press **Submit change**. You see each change, the words it came from and who must approve. Press **Approve as** on-call operator to watch the staged rollout.
2. Press **2. Public-sector boundary**, then **Submit change**. A government tenant asks to send logs to an outside vendor and keep a standby copy in Europe. It is blocked, with the failed checks named.
3. Press **3. Hostile request** and submit it. It tells the app to ignore the rules and join another customer's network, and is blocked.
4. Press **4. Bad rollout**, submit and approve. The simulated error rate jumps halfway and the change rolls back.

## What it does

- **Pick a request.** Four sample requests, or your own words for any of six tenants.
- **Cells and per-tenant isolation.** Where each tenant runs and whether its checks pass.
- **Replay eval.** Runs labelled requests through the rules and counts unsafe ones let through.

## How the AI is kept honest

Pattern rules read the request. A live model can read it too, and code then decides.

- **Code checks what the model returns.** A model change needs a known type and some text found in the request. The model cannot approve a change. The limit: an added change can override one the rules read, and so lift a block.
- **Isolation is checked on the proposed tenant before anything is applied.** The checks cover the encryption key, network paths, where the standby copy sits and where logs go. They test the app's own model of the fleet, not real infrastructure.
- **With the rules alone, an unrecognized part sends an unblocked request to a person.** A part with one recognized change and extra words is read as that change alone, so check the list of changes. A live model can clear such parts.
- **Each change keeps a chained log.** It records the request, the decision, approvals and the outcome. Editing an entry without recomputing its hash breaks the check. Someone who recomputes the hashes can get past it.

![A rollout that failed its health gate and rolled back](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/single-tenant-change-control/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[One static page] --> A[FastAPI app]
  A --> I[Request reader]
  I -.->|optional| M[Model gateway]
  I --> P[Policy and isolation checks]
  P --> R[Approval and simulated rollout]
  R --> L[Hash-chained log]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11, FastAPI, Pydantic, Uvicorn |
| Page | One static HTML file |
| State | In memory, no database |
| AI | Optional model behind a model gateway |
| Tests | pytest and Ruff |

## Run it

Needs Python 3.11 or newer. From the project folder:

```bash
pip install -e ".[dev]"
pytest -q
python -m changedesk.evaluate
uvicorn changedesk.api:app --port 8080
```

Then open http://127.0.0.1:8080. The third command fails if a labelled request gets the wrong outcome. To use a model, set `LLM_GATEWAY_URL` before the last command. Without it the rules read the request and the page says so.

## Technical details

- **Approval:** a low-risk change on a commercial tenant applies without approval. Higher risk needs an on-call operator, and public-sector tenants or the riskiest changes also need a security reviewer. Approver roles are buttons, not signed-in users.
- **Blocks:** a failed isolation check, an address range wider than /16 (/24 for public-sector tenants), naming another tenant by its exact hyphenated name, some phrases that ask to skip the rules, a public-sector tenant ending up without SAML, or a standby copy ending up in the home region.
- **Rollout:** four simulated stages with a 1% error limit.
- **Data and privacy:** changes live in memory, up to 300, and are lost on restart. With a gateway set and the box ticked, the request text and a visitor label are sent to it.
- **Limits:** the labelled cases and the rules were written together, so a clean score does not show how well free text from real customers is understood. The compliance rules are illustrative.
