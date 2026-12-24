# Network Prototype Bench

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://network-idea-prototype-bench-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![React](https://img.shields.io/badge/React-20232A?logo=react&logoColor=61DAFB)](https://react.dev/)
![Qwen2.5 3B](https://img.shields.io/badge/Qwen2.5-3B_Instruct-615CED)

A network product team has a question about its fiber circuits and wants to see it working before
anyone plans a sprint. This app turns the question into a prototype: live results, checks the
product owner can read, starter code and an API address.

**Live demo: [network-idea-prototype-bench-demo.tanglement.dev](https://network-idea-prototype-bench-demo.tanglement.dev)**

All customers, circuits, hubs and conduits are invented.

![A drafted transfer-window prototype with its filters and matching circuits](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/network-idea-prototype-bench/docs/main.webp)

## Try it

1. Press **AI transfer window**, then **Draft prototype**. **Drafted by** names the model or the built-in rules. The first answer can take a few seconds.
2. Read **Acceptance checks**. A small model sometimes writes "under 8 hours" where the question means over. If a check says **fail**, set the box beside **Transfer hours** to **over**. All four turn to **pass**.
3. Change the **Transfer hours** number from 8 to 100. Checks fail and **Publish prototype** switches off. Set it back to 8.
4. Under **Starter code**, open **test_prototype.py**. Your checks are now test cases. Press **Publish prototype**, then open the **Live endpoint** link to read the rows as JSON.
5. Press **One conduit cut**, then **Draft prototype**. Two government sites have two fibers and still fail on a single cut, because both fibers run in the same conduit.

## What it does

| Part | What it does |
|---|---|
| Business need | Four sample questions, or your own words |
| Drafted spec | Filters you can read and change: segment, hours, latency, single point of failure, encryption |
| Working prototype | Runs the spec over 18 circuits and shows only the columns the question needs |
| Acceptance checks | Circuits that must or must not be listed. Add or remove your own |
| Starter code | A FastAPI route, a pytest file and a TypeScript client, filled from the spec |
| Publish as an API | Serves the checked spec at its own address |

## How the AI is kept honest

- **The model writes a query, not code.** Its reply must parse into a small typed spec with allow-listed fields and operators. Anything else is rejected and nothing from it runs.
- **The checks come first.** The sample checks were written by hand with a reason each. The draft has no way to edit them.
- **No publish on red.** The server refuses unless every check passes and there is at least one circuit that must be listed and one that must not.
- **The author is named.** Each draft says whether a model or the phrase rules wrote it, and why a fallback happened.
- **The facts are computed, not guessed.** Shortest paths and single points of failure come from a graph search over the fiber, not from the model.

![Acceptance checks failing after the threshold was changed](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/network-idea-prototype-bench/docs/checks.webp)

## Architecture

```mermaid
flowchart LR
  U[React page] --> A[FastAPI]
  A --> D[Draft: model, else phrase rules]
  D --> S[Typed spec, allow-list]
  S --> E[Engine]
  F[Invented fiber graph] --> E
  E --> C[Acceptance checks]
  C --> P[Published endpoint]
  S --> G[Code templates]
```

## Stack

| Layer | Choice |
|---|---|
| Front end | TypeScript, React 18, Vite |
| API | Python 3.11, FastAPI, Pydantic |
| AI | Qwen2.5 3B Instruct or a hosted model, through a shared model gateway |
| Tests | pytest and Vitest |

## Run it

Needs Python 3.11 or newer and Node 22. Run from this folder.

```bash
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
(cd web && npm ci && npm run build)
export LLM_GATEWAY_URL=...   # optional, any OpenAI-style chat endpoint
uvicorn protobench.api:app --port 8080
```

Open http://localhost:8080. Run the tests with `pytest` and, in `web`, `npm test`.

## Technical details

- **Latency:** 0.6 ms plus 0.0098 ms for each kilometre of the shortest path to a cloud on-ramp. It is a model, not a measurement.
- **Single point of failure:** each conduit is cut in turn. If no path to an on-ramp is left, the circuit is marked.
- **Transfer hours:** the data volume divided by the bandwidth left at peak use. Protocol overhead is ignored.
- **Phrase rules:** they read segments, TB, hours, ms, conduit cuts and encryption. A question without a limit gets an explanation instead of a guess.
- **Privacy:** no accounts and no database. Requests are not stored. The text of a question is sent to the model gateway.
- **Limits:** 20 model calls a minute for the whole app. Published prototypes live in memory, at most 200, and are lost at restart.
- **Not included:** joins across tables, write actions and deployment of the starter code.
