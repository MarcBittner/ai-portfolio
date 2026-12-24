# Provider Loss Route Plan

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://provider-loss-route-plan-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![SciPy](https://img.shields.io/badge/SciPy-8CAAE6?logo=scipy&logoColor=white)](https://scipy.org/)
[![React](https://img.shields.io/badge/React-20232A?logo=react&logoColor=61DAFB)](https://react.dev/)

An AI service buys its answers from several model providers. Each route has a fallback, so a
failure looks covered. But when a provider goes down, all its routes fall back in the same minute
onto the same few limits. This app is for the person who owns that routing and its margin. It
shows who would get no answer, and works out the cheapest route table that loses as little as possible.

**Live demo: [provider-loss-route-plan-demo.tanglement.dev](https://provider-loss-route-plan-demo.tanglement.dev)**

All providers, models, prices and recordings are invented.

![Today's route table with one provider down: refused requests, broken tool calls and the load against each limit](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/provider-loss-route-plan/docs/screenshot.png)

## Try it

1. In the first box, press **Lose** Halden. With today's table, 35% of tokens at the busiest minute get no answer, 17% get a broken tool call, and 6% are private and reach a provider that keeps prompts.
2. Press **The plan**. The loss falls to 3%, and the bill falls from $10,503 to $10,164 a day. $201 of that is the price of surviving a loss.
3. In **What each provider really sends back**, press **Corvid**. Its tool call does not parse, so no tool traffic goes there. Press **Load the recording after the fix**. Now nothing is lost, for $10,047 a day.
4. Press **Show the order of changes**. It lists one route at a time, with the worst single loss after each step.
5. Set **Must survive any one loss, % of peak** to 85. The plan gets cheaper, and the page says what you accept.

## What it does

| Part | What it does |
|---|---|
| Lose a provider | Today's loss and the plan's loss for each provider |
| Route table | Where each route goes, what may not serve it and why, load and margin |
| What each provider really sends back | Five checks on a recorded stream that you can edit or replace |
| Test the connected model | Sends one live request and checks the stream, the request ID and the tool call |
| Carry it out | The order of changes, and the route table as JSON |
| Your own routes | The same work on your own providers, prices and traffic |

## How the AI is kept honest

- **A provider is judged by its recorded answer, not its price list.** Code puts the tool call together piece by piece, as a client does, and parses it. It also compares billed with sent tokens and looks for the cache price. An overcount of more than 2% makes that provider dearer in the plan.
- **Fallbacks are tested together.** The simulation lets a provider over its limit refuse the same share of old and new requests. The refused ones move on, which can hit a route that had nothing to do with the loss.
- **The plan goes through the same simulation.** A linear program picks the shares and the fallback shares. The rounded table then runs through the simulation that condemned today's table.
- **The page says who answered.** The test names the connected model's own answer, or says that it shows a sample recording because no model is there.

![The plan with the same provider down, after the repaired recording was loaded](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/provider-loss-route-plan/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  B[Browser: routes, recordings, settings] -->|whole state| A[FastAPI]
  A --> C[Contract checks]
  M[Connected model, optional] -->|live stream| C
  C --> S[Loss simulation]
  C --> P[Linear program]
  P -->|rounded table| S
  S --> B
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11, FastAPI, Pydantic |
| Planner | SciPy `linprog` with the HiGHS solver, NumPy |
| Screen | TypeScript, React, Vite |
| Model | Optional: a chat completions address in `LLM_GATEWAY_URL`, called with httpx |
| Tests | pytest, Vitest |

## Run it

Needs Python 3.11 and Node 22.

```bash
cd projects/provider-loss-route-plan
pip install -e ".[dev]"
pytest -q
cd web
npm ci
npm test
npm run build
cd ..
uvicorn routeplan.main:app --app-dir src --port 8080
```

Then open http://localhost:8080. `LLM_MODEL` and `LLM_API_KEY` are optional.

## Technical details

- **Privacy:** the server keeps no routes and no recordings. The browser sends its state with each request, so a restart loses nothing.
- **Rules of the plan:** healthy traffic stays where it is during a loss. A dedicated endpoint fails with its provider. A move must save more than 1% of the dearest price that route may use. Shares are whole percents.
- **Limits of the model:** it looks at one lost provider at a time, at the peak minute, with limits in tokens a minute. Slow answers count only through the time to first token you enter. A broken answer still counts as revenue. The bill for a day uses the shares of the peak minute all day. The setting caps the worst loss, so the other losses may be as large as that one.
- **Contract:** one recording stands for all models of a provider. Without a recording a provider is trusted.
- **Size:** 10 providers, 40 routes, 300 offers.
- **Not included:** sign-in, live traffic data, writing to a gateway. The table is a download.
