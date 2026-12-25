# Is this integration safe to switch on?

[![run it locally](https://img.shields.io/badge/run_it-locally-1f6feb)](#run-it)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A company connects its order system to finance and shipping and has to decide whether it is safe
to switch on. This app replays ten orders through two versions of the middle layer, breaks them in
set ways, checks sample sign-in claims, and ends in a go or no-go with a named role for each blocker.

This project has no live demo, so run it on your own machine (see Run it). The three customers,
their systems and all data are invented. No model is used.

![An order run with replayed webhooks and the reconciliation totals](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/integration-go-live-desk/docs/main.webp)

## Try it

1. Under **Customer** pick "Industrial distributor" and press **Read the handoff**. It lists what was received, the risks, the systems and the phases.
2. Set **Scenario** to duplicates and **Middleware** to the choice starting "Process in arrival order", then press **Run 10 orders**. Duplicate orders and an extra shipment appear. Switch to the choice starting "Verify signature" and run again: the replays are skipped and the totals balance.
3. With that second choice, run the tampered and schema-drift scenarios, and read the dead-letter count and the event table. Run erp-outage: the orders still arrive after errors.
4. Under **Case** pick "Okta SAML, signing certificate expired" and press **Check**. Then press **Send tampered webhook** and **Run GraphQL**.
5. Press **Decide with the choices above**. The result is NO-GO and names who acts next. Pick "Okta SAML, valid", set **Scenario** to duplicates, and decide again for GO.

## What it does

The app is one screen.

| Part | What it does |
|---|---|
| Handoff | What the customer handed over, risks, integrations and phase exit rules |
| Run the integration | Ten orders through the chosen middleware and scenario, with totals and odd events |
| Check identity | Claim checks on a sample SAML assertion or OAuth token |
| Webhook receiver and GraphQL connector | Takes a signed or a tampered test webhook from the page, and answers a small order query |
| Gate | Five checks, a decision and the role that owns each blocker |

## Why it is built this way

- **Two versions run the same events.** The hardened one checks the signature, drops repeated event ids, holds a shipment until its order exists and retries errors. Limit: it is a simulation in one process, with no network calls to real systems.
- **Retries wait and give up.** An order is tried up to four times; a missing field is not retried. Limit: the waits are counted, not slept.
- **What fails is kept and listed.** The hardened run puts bad events and unmatched shipments in a dead-letter list with a reason. Limit: the list lives only in the response.
- **The gate is a fixed list.** It looks at the totals, the dead-letter list, the signature setting, the identity checks and staging. Limit: it does not read the risk list, so an unnamed owner does not block it.

![A no-go result with the blocker and its owner](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/integration-go-live-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  P[Browser page] --> A[FastAPI app]
  A --> S[Simulated order events] --> M[Middleware, two policies]
  M --> E[Stand-in ERP]
  M --> T[Stand-in shipping]
  M --> G[Gate]
  I[Sample identity claims] --> G
```

## Stack

| Layer | Choice |
|---|---|
| API | Python, FastAPI, Pydantic |
| Integration | Middleware written in the project, with signed events |
| Page | One HTML file with a short script |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/integration-go-live-desk
./run.sh setup
./run.sh test
./run.sh serve
```

Then open http://127.0.0.1:8081 in a browser.

## Technical details

- **Identity:** the checks compare fields of sample claims. No signature, certificate or real identity provider is involved.
- **Signatures:** the webhook signature covers the event id, order, sequence and type, not the payload. The shared secret is a fixed demo value in the source.
- **Queries:** the connector supports one shape, an orders list with chosen fields and an optional first count. It is not a full GraphQL server.
- **Privacy:** nothing is stored and there is no sign-in.
- **Tests:** they cover the scenarios, the identity cases, the gate, the queries and the webhook receiver.
- **Not included:** real ERP, shipping or order systems, and a deployment.
