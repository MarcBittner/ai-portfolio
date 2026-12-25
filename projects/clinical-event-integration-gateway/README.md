# Clinical event integration gateway

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://clinical-event-integration-gateway-demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A clinic's scheduling system sends updates to its patient contact system (a CRM), which may
be slow or down. This demo simulates both, to show what guards against lost or
doubled records. It also sorts patient messages and estimates cloud costs.

**Live demo: [clinical-event-integration-gateway-demo.tanglement.ai](https://clinical-event-integration-gateway-demo.tanglement.ai)**

All patients and messages are invented.

![The gateway page after sending events to a simulated CRM](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/clinical-event-integration-gateway/docs/main.webp)

## Try it

1. Leave **CRM behaviour** on flaky and press **Send events (live over WebSocket)**. It shows 15 sent (12 events, 2 re-sent, 1 forged), 12 records written and a p95 of 1100 ms in simulated time.
2. Choose outage and send again. The **circuit breaker** trips and 12 events are dead-lettered (set aside undelivered), with a p50 of 2 ms. Untick the breaker and send again: p50 becomes 1090 ms.
3. Tick it again, choose slow and send. **written more than once** shows 1, because the CRM saved a record after the gateway had stopped waiting. Tick **CRM honours an idempotency key** and send again: it shows 0.
4. Press **Compare GCP, AWS, Azure**. Each gets reasons. Untick **carries PHI** (patient health information) and press it again: the security cost drops to 0.
5. Press **Run the pipeline** to see the sample message with name and email replaced. Press **Evaluate v1 vs v2**: v1 misses 2 urgent messages, v2 misses 0.

## What it does

| Part | What it does |
|---|---|
| Deliver webhooks | Sends generated, signed events to a simulated CRM: healthy, flaky, slow or down |
| Size the deployment | Estimates cost and shape on three clouds |
| Patient messages | Redacts, labels and drafts a reply, and compares two rule versions |

Delivery limits:

- A forged signature is rejected. The signature covers the timestamp and body, not the event id used to spot repeats.
- A re-sent id is skipped while **de-duplicate by event id** is ticked. The id is remembered before delivery, so a re-send of a failed event is skipped too.
- Each delivery gets up to three tries. With the breaker ticked, four failed calls in a row open it, and later events that pass both checks above are set aside.
- There is no replay of dead-lettered events. In the slow case, some of them did reach the CRM.

## How the AI is kept honest

A hosted model is optional and only rewords replies. Labels come from keyword rules.

- **The patient's message is not sent to the model.** It gets the label and the template reply. The limit: the visitor's forwarded network address, if present, goes along as a header.
- **With v2, listed urgent phrases get no drafted reply.** If the redacted message contains one, such as "chest pain" or "bleeding", the app marks it for the nurse line and calls no model. The limit: v1 lists only "chest pain", "pain in my chest" is not listed, and the name filter can swallow a capitalised symptom, as in "I am Bleeding". No nurse is contacted.
- **A template stands behind the model.** With no model gateway set, or when the connection is refused, the template is used. The limit: some addresses or replies end in an error.
- **Rule changes are scored.** Ten labelled messages are run through v1 and v2. The limit: ten messages prove little, and the prompt text on screen is not sent to any model.

The model's wording is checked for length and for exact copies of removed text, not for medical accuracy.

![Results for rule versions v1 and v2 on the labelled messages](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/clinical-event-integration-gateway/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] -->|WebSocket| A[FastAPI app]
  B -->|HTTP| A
  A --> G[Gateway: signatures, repeats, retries, breaker]
  G --> C[Simulated CRM]
  A --> P[Cloud cost planner]
  A --> M[Redact, label, template]
  M -.->|optional| L[Hosted model gateway]
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11 or later, FastAPI, Pydantic, Uvicorn, websockets |
| Page | One HTML file with its own script |
| AI | Optional model gateway set by `LLM_GATEWAY_URL` |
| Tests | pytest, httpx |
| Container | Dockerfile |

## Run it

Needs Python 3.11 or later.

```bash
cd projects/clinical-event-integration-gateway
./run.sh setup
./run.sh test
./run.sh serve   # http://127.0.0.1:8032
```

## Technical details

- **Events are simulated.** The app makes its own events and has no endpoint that receives outside webhooks. The CRM and clock are simulated.
- **Signatures:** HMAC-SHA256. The code has a 300 second age limit, but the simulation checks each event against its own timestamp, so it does not come into play.
- **Privacy:** the app code has no database and writes no files. Redaction covers only a few patterns: emails, some phone formats, "invoice" plus a number, and names after "I am", "I'm" or "my name is", with that capitalisation.
- **Cost figures:** illustrative list prices, not a quote. The mTLS named in the notes is not built here.
- **Its own routes include:** `/`, `/health`, `/api/modes`, `/api/run`, `/api/plan`, `/api/eval`, `/api/message`, and the WebSocket `/ws/run`.
- **Limit:** runs take 1 to 40 events.
