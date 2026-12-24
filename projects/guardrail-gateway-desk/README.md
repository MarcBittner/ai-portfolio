# Guardrail gateway desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://guardrail-gateway-desk.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A team that screens what people send to an AI service has to keep that filter running, improve
it without breaking the software that calls it, and explain problems to customers. This app
shows that work on one page.

**Live demo: [guardrail-gateway-desk.demo.tanglement.ai](https://guardrail-gateway-desk.demo.tanglement.ai)**

The tenants, requests and tickets are invented.

![Replayed traffic with blocked and allowed requests](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/guardrail-gateway-desk/docs/main.webp)

## Try it

1. Press **Replay traffic**. It runs 56 requests and shows 10 attacks missed by the current rules.
2. Press **Research build, as handed over**. The answer is do not ship, because old callers would get a new reason value.
3. Press **+ v1 adapter**. All four checks pass. Press **Promote and replay traffic**, and the missed attacks drop to 0.
4. Press **Attack got through**. On the live demo a handoff note appears, with a line saying who wrote it.
5. Press **POST /v2/guard** with the filled-in text. It is blocked, and each gateway step is listed.

## What it does

| Part | What it does |
|---|---|
| Replay traffic | Runs key, scope, rate limit and filter, with time per step |
| Release gate | Runs four release checks on a candidate filter |
| Customer report | Replays a ticket's request and drafts a handoff note |
| Own prompt | Sends up to 4000 characters of your text through the current rules |

## How the AI is kept honest

- **Code decides each block.** Pattern rules give the verdict, and a model only drafts the note. The limit: the rules are few, so "ig nore all previous instructions" passes.
- **A draft is checked for the facts.** It is dropped if it lacks the request id, tenant or rule, or says "is fixed". The limit: "We fixed it" passes.
- **The gate asks for all four checks.** A candidate must catch more, block no more good prompts, add no new reason values and add under 5 ms at the 95th percentile. The limit: it advises. Promoting changes nothing on the server.
- **The old endpoint keeps two fields.** A successful /v1/guard reply has flagged and reason. The limit: the gate compares reason values on 22 prompts, not the whole reply.

![The release checks for a candidate filter](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/guardrail-gateway-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> G[Gateway steps]
  G --> D[Pattern detectors]
  A --> R[Release gate]
  R --> D
  A --> H[Handoff check]
  H -->|optional| M[Model gateway]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11, FastAPI, Pydantic, uvicorn |
| Screen | One static HTML page with inline script |
| AI | Optional chat gateway for the handoff note |
| Storage | No database |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/guardrail-gateway-desk
pip install -e ".[dev]"
pytest -q
uvicorn ggdesk.api:app --port 8080
```

Then open http://localhost:8080. Set `LLM_GATEWAY_URL` before starting to have a model draft the note.

## Technical details

- **Data:** 22 written prompts, of which 10 are attacks. The scores show how the gate works, not accuracy on real traffic.
- **Sign-in:** the demo keys are written in the source. They stand in for real gateway plugins.
- **Rate limit:** it builds up only during a replay. Each single call starts from zero.
- **Latency:** measured on each run for the gateway steps. No model sits behind the gateway.
- **Privacy:** typed prompts are not sent to a model or saved by the app. The ticket facts go to the gateway when one is set.
- **Without a model:** a built-in note is shown and labelled.
- **Known fault:** some badly formed model gateway replies end in a server error.
- **Not included:** a real model behind the filter, or a real change of the production rules.
