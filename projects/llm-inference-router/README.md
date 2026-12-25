# A router that picks which language model answers

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://llm-inference-router.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

Small jobs rarely need the largest model.
This app ranks model providers by task and goal, and logs why it picked one.

**Live demo: [llm-inference-router.demo.tanglement.ai](https://llm-inference-router.demo.tanglement.ai)**

The five providers, their prices, speeds and quality scores are invented.

![The router page with a routed request, the provider list and the decision log](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/llm-inference-router/docs/main.webp)

## Try it

1. Press **Reset**, then **Send through router**. An alert is already in the box. You see the provider, task type, simulated cost and delay, and answer text with its tier.
2. In the log, press **Explain + replay**. It ranks all five and reruns the decision to the same choice.
3. Press **Break** beside the provider that answered, pick `cheapest` under **Optimize for**, and send again. The log shows that provider failing and the next one answering.
4. Press **Policy violation (card number)**, then **Send through router**. You see "Blocked before any provider call" and the rule that fired.
5. Press **Replay 40 synthetic requests**. Cards compare spend with using the largest model.

Visitors share one state.

## What it does

| Part of the page | What it does |
|---|---|
| Send a request | Sample prompts or your own text, plus a goal |
| Break a provider | Make a provider fail, then restore it |
| Decision log | The last 25 requests with outcome, provider, cost, delay and reason |
| Savings analytics | Spend, baseline, cache hits, fallbacks and blocks |
| Benchmark | The quality table the router reads, rebuilt from seed 0 or seed 7 |
| MCP tool server | Four tools that let an agent read the same data |

## How the AI is kept honest

- **A blocked request reaches no provider.** Before a chat request is cached or ranked, rules check the system text and last user message for patterns such as a card number or a US social security number. These are patterns only. A card number with two spaces between its groups, or with dots, passes.
- **A routed decision can be run again.** The ranking depends on the task type, a token estimate, the goal, the quality table and the providers shut off at that moment. The last two are stored with the decision. The log lives in memory, so a restart or **Reset** removes it.
- **A provider that keeps failing is left out.** After two failures in a row it is shut off, and later requests skip it. It stays off until **Restore**, **Reset** or a restart, but a repeat of an answered request with the same goal still comes from the cache.
- **Quality comes from a table, not from the prompt.** Each provider gets pass or fail on eight items per task type, from a seeded simulation. **Run seed 7** changes the table and, for some requests, the first choice.
- **Answer text carries its source.** A gateway reply shows the tier the gateway reports, a failed call shows `error`, and a cached answer keeps its first label. That tier is not the provider the router picked.

![The ranking behind one decision, with the replay result](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/llm-inference-router/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  C[Page, API client or MCP agent] --> A[FastAPI app]
  A --> P[Policy rules] --> H[Response cache] --> R[Ranking] --> S[Simulated providers]
  Q[Seeded benchmark table] --> R
  P -->|blocked| L
  H -->|hit| L
  A -.->|MCP route preview| R
  S --> L[(Decision log in memory)]
  A -.->|answer text, if a gateway is set| G[Model gateway]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11 or newer, FastAPI, Pydantic, Uvicorn |
| Page | One static HTML file with inline script |
| State | In memory, no database |
| Models | Five synthetic profiles in `providers.py`; answer text from a gateway set by `LLM_GATEWAY_URL` |
| Tests | pytest, and an offline replay with pass or fail checks |

## Run it

Needs Python 3.11 or newer and network access to install packages.

```bash
cd projects/llm-inference-router
./run.sh setup
./run.sh test
./run.sh eval
./run.sh serve   # http://127.0.0.1:8041
```

To get answer text, set `LLM_GATEWAY_URL` to a gateway that serves `/v1/chat/completions` without a key. Without it the page shows no answer text.

## Technical details

- **Privacy:** the first 240 characters of each routed or blocked request sit in a log that visitors can see. With a gateway set, it receives up to 1,500 characters of the last user message.
- **Ranking:** four goals (`balanced`, `cheapest`, `fastest`, `quality`). Each sets a quality floor and weights for cost and delay. If no provider clears the floor, only the best-scoring one is tried.
- **Caches:** a repeat of an answered request with the same goal costs nothing. A repeated system prompt on the same provider is billed at a tenth of the input price.
- **API:** `POST /v1/chat/completions` takes messages with plain-text content, plus `objective`. The `model` field is checked against the list but does not pin a provider. `POST /mcp` speaks JSON-RPC.
- **Limits:** the token estimate is about one per four characters. Routing calls no model vendor.
