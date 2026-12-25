# Turn a network question into a checked prototype

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://network-idea-prototype-bench-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![React](https://img.shields.io/badge/React-20232A?logo=react&logoColor=61DAFB)](https://react.dev/)

A network product team has a question about its fiber circuits and wants to see it working
before anyone plans the work. This app turns the question into a prototype: live results,
checks the product owner can read, starter code and an API address.

**Live demo: [network-idea-prototype-bench-demo.tanglement.dev](https://network-idea-prototype-bench-demo.tanglement.dev)**

All customers, circuits, hubs and conduits are invented.

![A drafted prototype with its filters and matching circuits](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/network-idea-prototype-bench/docs/main.webp)

## Try it

1. Press **AI transfer window**, then **Draft prototype**. The line starting "Drafted by" names the model or the built-in rules.
2. Read **Acceptance checks**. A small model sometimes writes "under 8 hours" where the question means over. If checks fail, set the box beside **Transfer hours** to "over". All four then pass.
3. Change the **Transfer hours** number from 8 to 100. Two checks fail and **Publish prototype** switches off. Set it back to 8.
4. Under **Starter code**, open **test_prototype.py**. Your checks are now test cases. Press **Publish prototype**, then open the live endpoint link to read the rows as JSON.
5. Press **One conduit cut**, then **Draft prototype**. Among the sites listed are some with two fibers in the same conduit.

## What it does

The app has one screen.

| Part | What it does |
|---|---|
| Business need | Four sample questions, or your own words |
| Drafted spec | Filters you can read and change |
| Working prototype | Runs the filters over 18 circuits and shows the columns the question needs |
| Acceptance checks | Circuits that must or must not be listed. You can add and remove them |
| Starter code | A FastAPI route, a pytest file and a TypeScript client, filled from the filters and the checks |
| Publish as an API | Serves the checked spec at its own address |

## How the AI is kept honest

- **The model writes a query, not code.** The JSON in its reply must fit a small typed query with listed fields and operators. A reply that does not fit that query is not used.
- **The draft cannot touch the checks.** The sample checks are written by hand, each with a reason. Editing the question yourself clears them.
- **A red check stops publishing.** The server wants every check it is sent to pass, with at least one circuit that must be listed and one that must not. It trusts the checks the caller sends.
- **The author is named.** Each draft says whether a model or the phrase rules wrote it, and why a fallback happened.
- **Network facts are computed.** Latency and single points of failure come from a shortest path search over the fiber, not from the model.

![Acceptance checks failing after the number was changed](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/network-idea-prototype-bench/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  U[React page] --> A[FastAPI service]
  A --> D[Draft by model or phrase rules]
  D --> S[Typed query]
  S --> E[Filter runner]
  F[Invented fiber graph] --> E
  E --> C[Acceptance checks]
  C --> P[Published address]
  S --> G[Code templates]
```

## Stack

| Layer | Choice |
|---|---|
| Page | TypeScript, React 18, Vite |
| Service | Python 3.11+, FastAPI, Pydantic |
| Model | Optional, through a gateway address in `LLM_GATEWAY_URL` |
| Tests | pytest and Vitest |

## Run it

Needs Node (the container image uses 22) and Python 3.11 or newer with the venv module.

```bash
cd projects/network-idea-prototype-bench
cd web && npm ci && npm test && npm run build && cd ..
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q
uvicorn protobench.api:app --port 8080
```

Then open http://127.0.0.1:8080. Without `LLM_GATEWAY_URL`, the phrase rules write each draft.

## Technical details

- **Query:** one to four filters over segment, link speed, free speed at peak, transfer hours, cloud latency, single points of failure and encryption.
- **Limits:** the model is called at most 20 times a minute, shared by all visitors. After that the phrase rules are tried.
- **Published addresses:** the newest 200 are kept, and a restart removes them.
- **Data:** 18 circuits, four hubs and two cloud entry points, written by hand.
- **Not included:** sign-in, real circuit data and any code written by the model.
