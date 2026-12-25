# Arbiter: a routing proxy for language models

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://arbiter.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)](https://www.sqlite.org/)

Teams that pay for language models often send easy work to the most expensive one. Arbiter sits
between an app and its models, compares answers from cheaper models with the original, and
builds routing rules from the scores.

**Live demo: [arbiter.demo.tanglement.ai](https://arbiter.demo.tanglement.ai)**

The demo traffic is invented by a built-in generator.

![The console with savings, quality and ranked opportunities](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/arbiter/docs/main.webp)

## Try it

1. Press **Observe: 60 requests**. The page sends 65 requests, the 60 plus repeats. Under **Measured opportunities** you see a repeated request and a long shared prompt.
2. Press **Route: 200 requests, floor 0.92**. **Routing rules** shows the rules that exist. On a fresh server with no model it stays empty.
3. Press **Route: strict floor 0.99** and compare. A rule then reroutes only if its score is 0.99 or more.
4. Change **Requests**, press **Simulate traffic**, then **Reset** to clear the log.

## What it does

| Part | What it does |
|---|---|
| Routing mode | The page offers `off`, `observe` (compare, apply no rules) and `route` |
| Realized savings | Requests, cost, saved dollars, retained quality and cache hits |
| Savings over time | Baseline and served cost over the logged traffic |
| Measured opportunities | Rerouting, repeated request and shared prompt findings |
| Price-list projection | Re-prices measured token counts at three list-price pairs |
| Routing rules | Lists the routing rules |
| Model registry | Each model's prices, tier and availability |
| Measured quality | Scores recorded by the comparisons |

An app can also use it directly through `/v1/chat/completions`, in the OpenAI message shape.

## How the AI is kept honest

- **A score below the floor stops a rule.** In route mode, a request not answered from cache is not rerouted by a rule whose stored score is under the floor. The score is 65% a judge model and 35% text checks, comparing the two answers. Limit: if the judge gives no score, text checks decide alone, and the simulator can build a rule from one comparison.
- **Observe mode applies no rules.** Limit: an answer cached in route mode can be served again after switching. A failed model call can return a reply starting `[offline]` with status 200 instead of an error, and some bad replies end in a 500.
- **The log does not store prompt or answer text.** It is a SQLite file of figures such as counts, costs and hashes, plus the model name as sent. Limit: answer text is held in memory, and comparisons send the prompt to other models.
- **Exact repeats can come from cache.** With the mode on observe or route and the cache on, this applies at temperature 0, for 15 minutes. Limit: a request with no temperature counts as 0, and the response format is not part of the match.
- **Served costs use list prices held in the registry.** The price-list projection has its own three price pairs. When the simulator stands a free model in for a paid one, the figures are a projection, not spend. Limit: the registry prices are typed into the code, not fetched from providers.

![The routing rules and the measured quality behind them](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/arbiter/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  C[App or console] --> A[FastAPI proxy]
  A --> K[Classify task]
  K --> R[Cache and rules]
  R --> M[Anthropic, OpenAI, OpenRouter, Ollama or gateway]
  M --> Q[Compare and score]
  A --> S[(SQLite log)]
  Q --> S
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11, FastAPI, Pydantic, uvicorn |
| Page | one static HTML file |
| Data | SQLite |
| Models | Anthropic, OpenAI, OpenRouter, Ollama or a gateway, when configured |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/arbiter
./run.sh setup
./run.sh test
./run.sh demo
./run.sh serve   # port 8030
```

With no model reachable, `./run.sh demo` still shows the cache findings and measures no quality. With only Ollama or only an OpenRouter key, `./run.sh demo` measures nothing, because its baseline is then a free model.

## Technical details

- **Access:** there is no login. Anyone who can reach the server can use its provider keys, change the mode and rules, and clear the log.
- **Comparisons:** up to two cheaper models are tried against the baseline, before the reply is returned, so sampled requests take longer and cost tokens.
- **Saving rules by hand** (**Save rules**, or `/rules`) drops their scores, so they no longer clear a floor above 0. In `route` mode, **Simulate traffic** can replace them with generated rules.
- **Request shape:** a list as message content is refused with 422. A request for streaming gets one plain reply, and tool fields are not passed on.
- **State:** the mode, floor and rules are kept in the database file. The response cache is in memory.
- **Not included:** user accounts, budgets, rate limits, automatic rollback when quality drops.
