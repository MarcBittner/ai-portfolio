# Provider onboarding workbench

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://provider-onboarding-conformance.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![Pydantic](https://img.shields.io/badge/Pydantic-E92063)](https://docs.pydantic.dev/)

A service that sends requests to several AI model providers has to check each new one before
using it. Providers differ in small ways that break callers. This app tests a provider,
smooths over the differences, then routes requests and hides a provider that goes bad.

**Live demo: [provider-onboarding-conformance.demo.tanglement.ai](https://provider-onboarding-conformance.demo.tanglement.ai)**

The simulated providers and their prices are invented. One optional real model is marked as such.

![Conformance results for a new provider, raw and after the adapter](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/provider-onboarding-conformance/docs/main.webp)

## Try it

1. Press **Run conformance suite**. A table shows each check raw and after the adapter, with the fixes used.
2. Press **Go live**, then press **Send**. The request is served by stratus, the new provider.
3. Press the "Break stratus (outage) and resend" button. The request falls back to another provider.
4. Choose "Policy: secret in prompt" in the sample list and press **Send**. It is blocked before any provider call.
5. Press **Run probe round (tick)** twice. Stratus is hidden, with a regression test written from the incident.

## What it does

| Part | What it does |
|---|---|
| Onboard a provider | Runs checks on a pasted spec, then offers go live and a launch brief |
| Fleet and endpoint lifecycle | Probes each simulated provider and hides or restores it |
| Router playground and decision log | Ranks providers for a request and records why |
| Savings and benchmark | Spend against the eligible provider with the highest output price, and quality scores |

## How the AI is kept honest

The routing, checks and readiness are code. A model is used for the launch brief and as one optional live provider.

- **Readiness comes from checks, not from the model.** The server refuses go live until its own report is ready. The limit: the checklist lines for context window, pricing and embargo are always marked as passed.
- **A model brief is screened before it is shown.** A brief longer than 600 characters is replaced by a template. The limit: it does not prove the sentences are right.
- **The brief uses the report the browser sends back.** The limit: a caller can send a made-up report, so read the table, not the brief.
- **A secret-shaped prompt is blocked before routing.** The limit: some other key formats pass.
- **A routing choice can be replayed.** The log stores the inputs and the fleet as it was. The limit: replay covers the ranking and policy, not the provider's answer.

![The decision log after a fallback and a blocked request](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/provider-onboarding-conformance/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser] --> A[FastAPI app]
  A --> C[Conformance suite]
  C --> S[Simulated providers]
  A --> R[Policy gate and ranking]
  R --> S
  R -.->|optional| M[LLM gateway]
  A -.->|brief| M
  R --> L[(Decision log in memory)]
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11, FastAPI, Pydantic, Uvicorn |
| Screen | One HTML page with its own script |
| Model | Optional, through an LLM gateway |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer. The tests take about two minutes.

```bash
cd projects/provider-onboarding-conformance
pip install -e ".[dev]"
pytest
uvicorn provider_onboarding.api:app --port 8080
```

Then open http://localhost:8080. Set `LLM_GATEWAY_URL` to add the real model and model briefs.

## Technical details

- **Checks:** chat shape, response id, usage counts and total, finish reasons, error format, streaming, tool calls and their arguments, reasoning text, cached tokens, context window and latency.
- **Adapter:** rewrites several known differences. A model that ignores tools has no fix.
- **Lifecycle:** each tick probes each simulated provider, and when the probe succeeds it checks latency and 20 test prompts. Two bad rounds in a row hide a provider and two clean ones restore it.
- **Privacy:** the sandbox is kept in memory under a random id held by the browser tab. Text sent to the real model goes to the gateway, so type nothing private.
- **Not included:** sign-in, a database and real provider accounts.
