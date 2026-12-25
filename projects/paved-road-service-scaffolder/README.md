# Paved-road service scaffolder

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://paved-road-service-scaffolder.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A product engineer who needs a new service often waits for the platform team to check it and set it up. Here they describe it in plain English. The app checks the request against platform standards, writes the infrastructure files and waits for a person to approve.

**Live demo: [paved-road-service-scaffolder.demo.tanglement.ai](https://paved-road-service-scaffolder.demo.tanglement.ai)**

The sample requests are invented, and the app provisions nothing.

![A request, what the app understood, and its findings](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/paved-road-service-scaffolder/docs/main.webp)

## Try it

1. Press **Payout status webhook (messy request)**. The left table lists most fields read, many with the start of the sentence they came from. The right side shows six findings, five of them blocking, each with a short note.
2. Press **Apply every platform default**. The findings clear.
3. Open **2. Generated pack** to read the Terraform, the alerts, the deploy pipeline, the cost estimate and the roles.
4. Open **3. Approval and audit**. The button **Provision (simulated)** is greyed out. Press **Approve**, then **Provision (simulated)**. The log shows each step with a hash.
5. Open **Eval** to see the checks scored on labelled requests.

## Screens

| Screen | What it does |
|---|---|
| Request and review | Takes a sample or your own text. Shows most fields read from it and the findings, each with its fix. |
| Generated pack | Shows `main.tf`, `monitoring.tf`, a deploy workflow, a monthly cost table and the service account roles. |
| Approval and audit | Takes an approver name, approves, then simulates provisioning. Shows the audit log. |
| Eval | Shows precision and recall for each rule, and whether the gate passes. |

## Why it is built this way

- **Code decides, the model narrates.** Reading the request, the nine rules, the fixes, the files and the cost are plain functions. The model writes a note on a finding. A reply containing a run of digits that is not in the facts is replaced by a template. Limit: numbers spelled as words pass.
- **Roles come from what the service uses.** The generated Terraform builds its role list from the database, topics, dead-letter setting and secrets, plus log and metric writing. A requested editor or owner role is not copied; the words "editor role" or "owner role" also raise a finding. Limit: the role list is a fixed mapping in this app, not a review of real access.
- **Approval waits for blocking findings.** Approve is refused while a blocking finding is open or the approver name is empty. After approval, further fixes are refused. Limit: the name is free text, not a sign-in, and drafting again starts a new request.
- **Fixes are checked by an eval.** On seven labelled requests it applies the default fixes and confirms that no finding is left. Limit: this covers those seven requests, not your own text.

![The approval screen with its audit log](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/paved-road-service-scaffolder/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  P[Browser page] --> A[FastAPI app]
  A --> I[Read the request with patterns]
  I --> R[Nine rules and fixes]
  R --> G[Infrastructure files, alerts, cost]
  R --> H[Approval and hash-chained log]
  A -. optional note .-> M[Model gateway]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11, FastAPI, Uvicorn, Pydantic, one HTML page |
| Notes | An optional chat-completions gateway, with a template when it is absent or unreachable |
| Storage | In memory, lost on restart |
| Tests | pytest, and an offline eval with floors |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/paved-road-service-scaffolder
pip install -e ".[dev]"
pytest -q
python -m paveroad.evaluate               # rewrites eval-report.md
uvicorn paveroad.api:app --port 8030      # open http://127.0.0.1:8030
```

Set `LLM_GATEWAY_URL` to a gateway with a chat-completions route that needs no key or model name. The tests and the eval do not need a model.

## Technical details

- **Reading a request:** regular expressions over the text. They can miss a detail or read a negation such as "no audit logs" as a yes, and they take one topic each way. Phrase it like the samples.
- **Requests:** text over 4,000 characters after extra spaces are collapsed, or 5,000 before, is rejected.
- **Rules:** dead-letter topic, basic roles, secrets in environment variables, public ingress for financial data, service level target and synthetic check, audit logs with retention, cost labels, runtime, staging before prod. The retention window and the target floor are this demo's standards, not legal advice.
- **Generated files:** text only, and Terraform is not run. For a public money endpoint the fix changes the ingress setting and adds a Cloud Armor policy. The files do not create the load balancer, attach the policy or check request signatures.
- **Cost:** fixed illustrative prices, not a quote.
- **Privacy:** requests are kept in memory, up to 200 sessions, under an id the browser makes up. With a gateway set, finding details, the service name and the visitor's address are sent to it.
- **Audit log:** each later entry holds the hash of the one before it. Nothing in the app re-verifies the chain.
- **Not included:** sign-in, a database, real cloud calls.
