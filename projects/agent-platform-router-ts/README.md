# Agent platform router

[![run it locally](https://img.shields.io/badge/run_it-locally-1f6feb)](#run-it)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)

Apps that call AI models need to keep sensitive text out, pick a model for each request and
cope when one fails. This service puts those jobs behind one front door and counts what
happens.

There is no hosted demo at present, so run it on your own machine. The sample requests are invented.

![A routed request with its model ranking and attempts](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/agent-platform-router-ts/docs/main.webp)

## Try it

Start it as shown under Run it, with no real model behind it, and open the page.

1. Press **Send through router**. You see the model ranking, each failed attempt, and then an answer from the offline template.
2. Press **Sample: card number**, then **Send through router**. The request is blocked before any model is tried. **Sample: injection** works the same way.
3. Choose **Break the top-ranked model** and **Optimize for quality**, type an ordinary question and send. The first attempt shows an injected failure.
4. Press **Run evals (routing and guardrails, no model spend)**. All 8 cases pass.
5. Look under Observability for the counts, then press **Call list_models over MCP**.

## What it does

| Part | What it does |
|---|---|
| Guardrails | Refuses card numbers, dashed social security numbers, some keys, override phrases and long prompts |
| Ranking | Scores model profiles for cost, speed or quality |
| Fallback | Tries the next profile when one fails, with the offline template last |
| Spend cap | Limits model calls in total and per caller name |
| Observability | Counts requests, blocks, failures, cost and latency, also as Prometheus text |
| MCP server | Offers routing, model list, guardrail check, metrics and evals as tools |

## Why it is built this way

- **Checks run before routing.** A blocked prompt reaches no model. Limit: these are text patterns, so a card number typed with dots gets through.
- **Ranking is plain arithmetic.** The score uses the model profile, the task, the goal and the prompt length, so it can be tested. Limit: prices, speeds and quality scores are figures written in the code, not measurements.
- **A failed call is not the end.** The router moves down the ranking. Limit: the three gateway profiles ask the same gateway for the same model name, and if the template is broken too, the request fails.
- **Spend is capped.** By default the service allows 300 model attempts, and 20 per caller name. Limit: counts reset on restart, web callers are named by a header they can set, and MCP calls and live evals use shared names.

![The eval table after a run without model calls](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/agent-platform-router-ts/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  C[Page, API or MCP client] --> S[Node server]
  S --> G[Guardrails]
  G --> R[Ranking]
  R --> M[Gateway models]
  R --> B[Bedrock, optional]
  R --> O[Offline template]
  S --> X[Metrics]
```

## Stack

| Layer | Choice |
|---|---|
| Server | TypeScript run directly by Node 22 |
| Model calls | AI SDK with its compatible and Bedrock providers |
| Tools protocol | Model Context Protocol SDK, with zod for inputs |
| Storage | In memory |
| Tests | Node's built-in test runner with fake models |

## Run it

Needs Node 22.18 or newer.

```bash
npm install
npm test
LLM_GATEWAY_URL=http://localhost:9 npm start
```

Then open http://localhost:8080. The address above points at nothing, so the calls fail over to the template. Point it at a real gateway to get model answers.

## Technical details

- **Models:** the gateway serves the small, mid and large profiles. Bedrock is added when `PROVIDER` is `bedrock` and AWS credentials and a region are set.
- **Without a gateway:** if `LLM_GATEWAY_URL` is unset and Bedrock is off, only the offline template is enabled, and the routing eval cases fail.
- **Settings:** `UPSTREAM_BUDGET` sets the total cap.
- **Guardrail scope:** only the prompt is checked, not the answer.
- **Privacy:** there is no sign-in. `/api/metrics` shows recent results to anyone who can reach the server, including answer text.
- **Tests:** they cover the guardrails, ranking, fallback, evals and the spend cap, with no network.
- **Not included:** no authentication, no stored history and no streaming of answers.
