# Zero-ticket tenant onboarding

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://zero-ticket-tenant-onboarding.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
![Python](https://img.shields.io/badge/python-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)

A product team asks for a cloud environment in plain English instead of filing a ticket. The app reads the request, checks it against rules and shows what the team would get. Some requests pass alone, some need a second person, and some are blocked.

**Live demo: [https://zero-ticket-tenant-onboarding.demo.tanglement.ai](https://zero-ticket-tenant-onboarding.demo.tanglement.ai)**

All data is invented, and nothing is created in a real cloud.

![A request read into fields and checked](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/zero-ticket-tenant-onboarding/docs/main.webp)

## Try it

1. Click **New team, no ticket**, then **Send request**. You see the fields that were read, and `self-service`. Press **Provision**.
2. Click **Production with patient data**, then **Send request**. It needs approval. Type `priya.n@example.com` under **Approver email** and press **Approve and provision**: refused. On a fresh page, another address works.
3. Click **Risky ask**, then **Send request**. It is blocked for four reasons.
4. Open **2. Fleet, cost and lifecycle**. Press **Upgrade** or **Retire** and read the audit log.
5. Open **3. How often the guardrails are right**. It shows two requests the rules get wrong.

## Screens

| Screen | What it does |
| --- | --- |
| 1. Ask for a tenant | Reads a request and shows the checks. Unless blocked, it shows eight setup steps as Terraform and YAML |
| 2. Fleet, cost and lifecycle | Owner, spend forecast (spend to date once retired) and cluster version per tenant, flags such as long idle time, and the latest audit entries |
| 3. How often the guardrails are right | Scores 14 hand-written requests using the rules alone |

## How the AI is kept honest

- **The model only fills gaps.** Where the pattern rules read a field, their value wins. The model may add a team, owner, core count or budget they did not read, if a loose text match finds it. The limit: the match is loose, so a price or part of a word can pass.
- **Code decides what is allowed.** Broad roles, public data stores, switching off controls and a missing owner block a request. Otherwise, amounts read as above 64 cores, $10,000 a month or 50 million tokens need approval, as does production read as holding patient data. The limit: the patterns miss rewordings.
- **An approval needs a name other than the recorded owner.** The server refuses an empty name and an exact copy of the owner address it recorded, ignoring case. The limit: there is no login, and the owner is read from the text, so it can be the wrong address.
- **The audit log is hash chained.** Each entry after the first holds the previous entry's hash, and the server checks the chain. The limit: it lives in memory with no outside copy, so a fully rewritten chain would pass.

![A risky request blocked, with the reasons](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/zero-ticket-tenant-onboarding/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  P[Web page] --> A[FastAPI app]
  A -.optional.-> G[Model gateway]
  A --> I[Read request]
  G -.values.-> I
  I --> C[Guardrails]
  C --> S[Setup steps as text]
  C --> F[Fleet and audit log]
```

## Stack

| Layer | Choice |
| --- | --- |
| Language | Python 3.11 or newer |
| Server | FastAPI and Uvicorn |
| Page | One static HTML file |
| Database | None |
| Model | Optional, through an HTTP gateway set by `LLM_GATEWAY_URL` |

## Run it

You need Python 3.11 or newer.

```bash
cd projects/zero-ticket-tenant-onboarding
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
python -m ruff check src tests && pytest -q
uvicorn tenantdoor.api:app --port 8080
```

## Technical details

**Data and privacy.** With a gateway set, it receives your request text and a visitor id, taken from a proxy header if there is one. State is kept in memory for up to 200 sessions, and a reload starts a new one. Each session starts with six invented tenants.

**Made-up figures.** The step durations, the 11-day ticket baseline, the token price and the tenant fleet are not measurements.

**What to read with care.**
- Amounts can be misread. \$25k is read as 25 dollars and "1,000 cores" as 0 cores. Either can then pass as self-service.
- The Terraform and YAML are illustrations and are never applied.
- Some gateway faults cause a server error.
- In a real platform, cloud policy and role-based access would have to enforce these rules.

**Tests.** `pytest -q` covers the sample requests, approval, provisioning, retiring and a tampered log. No live model is scored.

**Not included.** Login, a database, and any connection to Azure, AKS or a code host.
