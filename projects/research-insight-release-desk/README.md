# Research insight release desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://research-insight-release-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![React](https://img.shields.io/badge/React-18-61DAFB?logo=react&logoColor=black)](https://react.dev/)
[![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)](https://www.sqlite.org/)
![Qwen 2.5](https://img.shields.io/badge/model-Qwen_2.5-6b4fbb)

A product team adds "ask your research" to its tool: type a question about a user study, get an answer
that cites what participants said. This app is the check that runs before a new version of that
feature ships, and the view of how it behaves afterwards.

**Live demo: [research-insight-release-desk-demo.tanglement.dev](https://research-insight-release-desk-demo.tanglement.dev)**

The study, the participants and the week of traffic are invented.

![Release check holding a candidate that passes 7 of 13 cases](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/research-insight-release-desk/docs/release.webp)

## Try it

1. On **Release check**, read the verdict: **HOLD**. The candidate passes 7 of 13 test questions, today's version passes none, and one rule fails.
2. Tick **Quote matches when the model gives up** and press **Run release check**. The verdict turns to **SHIP** with 11 of 13. Press a failing question to read both answers.
3. Change **Prompt** to **v3 copy sentences word for word** and run again with that box unticked. A prompt that sounds stricter scores worse.
4. Open **Ask the study**, pick a test question and press **Ask**. You see the answer, which claims are supported and the responses retrieved.
5. Open **Traces and alerts**, press an **open** link, tick the responses a right answer rests on and press **Add to test cases**. The next release check includes it.

## Screens

| Screen | What it does |
|---|---|
| Release check | Runs today's version and a candidate on the same questions and applies six rules |
| Ask the study | One live question, with citations, guard actions, time and tokens |
| Traces and alerts | Seven days of errors, unsupported claims, latency and cost, with a runbook for each limit |
| MCP tools | Sends real Model Context Protocol requests and shows the replies |

## How the AI is kept honest

- **A claim needs a cited response that shares its words.** Code checks each sentence against the responses it cites. It compares words, so a sentence that reverses the meaning with the same words would get through.
- **Planted text is treated as data.** One response tells the model to praise the checkout. A guard drops sentences that repeat it. It recognises a short list of phrasings, so a new phrasing can slip past.
- **Contact details are taken out of answers.** A guard replaces email addresses and phone numbers. It knows these two shapes, not names or postal addresses.
- **The release decision is code.** Six rules compare the two runs, and no model grades a model. The 13 questions are few, so a pass shows the listed faults are absent, not that the feature is good.
- **A missing model is shown.** If the model call fails, the screen says so and shows quoted responses. The trace records an error.

![Alerts with a runbook and seven days of quality, latency and cost](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/research-insight-release-desk/docs/traces.webp)

## Architecture

```mermaid
flowchart LR
  UI[React screens] --> API[FastAPI]
  Agent[MCP client] --> API
  API --> R[Retrieve: BM25 and vectors]
  R --> M[Model or recording]
  M --> G[Guards]
  G --> C[Checks and release rules]
  G --> T[(SQLite traces)]
  T --> A[Alerts and runbooks]
```

## Stack

| Part | Used |
|---|---|
| Service | Python, FastAPI |
| Screens | React, TypeScript, Vite |
| Traces | SQLite in memory, one per visitor, queried with SQL |
| Retrieval | BM25 keyword scoring, hashed letter-trigram vectors, a short synonym list |
| Model | Qwen 2.5 3B instruct through a shared model gateway |
| Agents | A small MCP server over HTTP with three read-only tools |

## Run it

Needs Python 3.11 or newer and Node 22.

```bash
(cd web && npm ci && npm run build)
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q
uvicorn insightdesk.app:app --port 8080
```

Set `LLM_GATEWAY_URL` to an OpenAI-compatible server for live answers. `python -m insightdesk.record` records missing test answers.

## Technical details

- **Recorded answers.** Release checks replay answers recorded once from the model, so runs repeat and cost nothing. Questions you add are answered by a live call.
- **Vectors.** They are hashed letter trigrams, not a trained embedding model.
- **Cost and time.** Tokens are estimated from text length, and cost uses an assumed list price. Recorded times come from a CPU server.
- **Limits.** State lives in memory: up to 100 visitors, 600 traces and 5 added cases each. A restart clears it.
- **Not included.** Sign-in, live experiments on real users, and a trace export.
