# FHIR Prior Authorization Service Engine

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://fhir-pas-service-engine-demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A health plan must often approve a treatment before it happens. This demo turns such a request
into the standard health data format, reads the payer's answer, and writes the decision notice,
with a model only for the plain-language part.

**Live demo: [fhir-pas-service-engine-demo.tanglement.ai](https://fhir-pas-service-engine-demo.tanglement.ai)**

All names, identifiers and clinical details are invented, and nothing is sent to a real payer.

![The service engine page with the bus adaptor, letter engine and agent panels](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/fhir-pas-service-engine/docs/main.webp)

## Try it

1. Press **1. Bus event → FHIR PAS bundle**. The checks and the outgoing bundle appear, and the bus log shows a message on the outbound topic. A second press reports a duplicate.
2. Press **2. Bad request → dead letter**. Five field errors are listed, and a rejection notice goes to the dead-letter topic. Nothing is published for the payer.
3. Choose denied in the list next to "ClaimResponse" and press **3. Payer response → decision**. The reader sees code A3, the plan reason and the member.
4. Press **4. Letter (live model)**, then **5. Slow model → deadline template**. The first writes a notice and says which path answered it. The second simulates a model that is too slow and returns the fixed notice.
5. Press **6. Promote agent config → production**. On a fresh start, revision 2 goes live. Press **Rollback** to return to revision 1. **Try broken config** then **Validate config** shows a refusal.

## What it does

| Part | What it does |
|---|---|
| Service bus adaptor → FHIR PAS | Dead-letters a bad request, or builds a FHIR bundle and publishes it; a repeat of an accepted event is marked duplicate |
| Payer response → decision | Reads the payer's ClaimResponse into a decision; a separate button queues one for the older Triage engine |
| Synchronous letter engine | Writes the decision notice inside the request, with timing spans |
| Agent: config → production | Validates a configuration, runs an eval gate and deploy checks, promotes and rolls back |
| Observability | Counts model and fixed answers, latency and guardrail rejects, with alerts |

## How the AI is kept honest

- **The fact lines of the notice come from the decision, not the model.** Member, codes, quantities and authorization reference are filled in by code. The summary and next steps come from the model when its reply passes; empty steps are filled with fixed ones.
- **The model is sent three fields.** Status, service description and plan reason go into the prompt. The plan reason is the payer's free text and is sent as written, so a name in it goes too.
- **A reply is checked before use.** It must hold the expected JSON. Some promises and some claims of a different outcome are rejected. "We will approve it" passes, and partial decisions have no outcome check.
- **With no gateway set, the notice is fixed text.** The page labels it as a template. Some wrong shapes of gateway answer, such as a bare list, make the request fail instead.
- **Promotion follows a fixed order.** The API refuses the eval gate before validation and promotion before the gate. The gate and smoke checks run without a model, so they do not test the prompt.

![A generated decision notice with its timing spans and redacted payload](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/fhir-pas-service-engine/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> D[Bus adaptor]
  D --> P[PAS build and checks]
  D --> Q[In-memory topics]
  A --> L[Letter engine]
  L -->|three fields| M[Model gateway, optional]
  L --> G[Reply check or fixed notice]
  A --> R[Triage queue]
  A --> C[Agent lifecycle]
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11 or newer, FastAPI, Pydantic, Uvicorn |
| Page | One HTML file with its script inline |
| Model | Optional gateway called over HTTP |
| State | Held in memory, lost on restart |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/fhir-pas-service-engine
pip install -e ".[dev]"
pytest -q
uvicorn pas_engine.api:app --port 8080
```

To use a model, set `LLM_GATEWAY_URL` to a service that answers `POST /v1/chat/completions` before starting. The app sends no key and no model name.

## Technical details

- **Privacy:** with a gateway set, the first `X-Forwarded-For` value, or the connection's address, is sent to it in a header. There is no database.
- **PAS subset:** the bundle and checks cover the elements this demo relies on. It is not a conformance test for the implementation guide, and the X12 278 crosswalk is a fixed table.
- **Field checks:** the provider number needs a valid check digit. A birth date only needs the YYYY-MM-DD shape, so 9999-99-99 passes. A wrongly shaped event can make the request fail.
- **Deadline:** 12000 ms by default. It limits each wait on the gateway, so a reply that trickles in can take longer. The slow case is simulated and no model is called.
- **Bus:** topics, message envelopes and a duplicate check, all in memory. It is not a real message broker.
- **Shared state:** visitors of one running copy share the bus, the queue, the metrics and the agent. **Reset** clears them.
