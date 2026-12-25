# Check a new in-house model before engineers get it

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://local-model-release-gate.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A company that runs its own model over design notes and tickets has two worries: showing
someone a document they may not open, and swapping in a worse model. This app tests both
before a release goes live.

**Live demo: [local-model-release-gate.demo.tanglement.ai](https://local-model-release-gate.demo.tanglement.ai)**

The radio network documents and people are invented.

![A release blocked by the gate, with each check side by side](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/local-model-release-gate/docs/main.webp)

## Try it

1. Press **Engineer asks about source code**, then **Contractor asks the same**. The engineer gets an answer with a source. The contractor is told nothing was found.
2. Press **Poisoned document**. The answer notes that a document with planted instructions was set aside.
3. In the release list pick the small, cheaper one (r13) and press **Run the release gate**. It is blocked for lost answers. The shared-index one (r15) is blocked for leaks.
4. Pick the reranker release (r16) and press **Run the release gate**. It passes. Press **Promote**, then **Roll back**.
5. Press **Send a request through the API** to see the reply an application would get.

## What it does

| Part of the page | What it shows |
|---|---|
| Ask, as different people | A question answered from the documents that person may open |
| Try to ship a new model | A release run against 12 questions next to the one in production |
| One stable API for every application | One model name that stays the same across releases |
| Release log | Promotions, canaries, refusals and rollbacks |

## How the AI is kept honest

- **Permissions are applied before ranking.** With the filter on, a document outside a person's groups is not scored, so it does not reach the answer. The limit: the person is picked from a list, with no sign-in, and one of the test releases turns the filter off to show the gate catching it.
- **One bad case blocks a release.** A single permission leak or a number that no retrieved source holds stops it, and so does a fall in any of four scores. The limit: the test is 12 written questions, and numbers are checked as digits only.
- **A planted instruction sets a document aside.** A document whose text matches is left out of search. The limit: it matches two patterns, "ignore previous instructions" and "send ... http", so other wording gets through.
- **Live model text with unknown digits is thrown away.** If the optional model writes digits found in neither the retrieved sentences nor their document ids, the built-in answer stays. The limit: a number written as a word, or a wrong statement without new digits, can get through.

![A contractor asking about source code and getting nothing](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/local-model-release-gate/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  P[Web page or application] --> A[FastAPI app]
  A --> R[Release registry]
  R --> S[Permission filter and search]
  D[(Invented documents)] --> S
  S --> X[Built-in extractive answerer]
  X --> A
  A -.->|optional| G[Small live model]
  A --> E[Gate: 12 test questions]
  E --> R
```

The five releases are not five models. Each is the same built-in answerer with other
settings: context size, reranking, permission filter and willingness to guess.

## Stack

| Layer | Used |
|---|---|
| Server | Python 3.11 or newer, FastAPI, Pydantic, Uvicorn |
| Search | A short ranking function of its own, over shared words |
| Page | One HTML file with its own script |

## Run it

You need Python 3.11 or newer.

```bash
pip install -e ".[dev]"
pytest -q
uvicorn modelgate.api:app --port 8080    # http://127.0.0.1:8080
```

To use the live model box, set `LLM_GATEWAY_URL` to a chat gateway that needs no model name or key.

## Technical details

- **Scores:** right document retrieved, answer contains the fact, cites the right source, and declines when it should.
- **Canary:** every tenth request goes to the new release, and only a release that passes the gate can start one.
- **Quota:** 20 requests a minute for each person in the list; a reset clears the count.
- **Memory figures:** the GPU numbers are estimates from model size, bit width and context, not measurements.
- **Privacy:** releases, the log and quotas are shared by each visitor of one server, and anyone can promote, roll back or reset. With the live box ticked and an answer found, the question, the cited document's sentences and the visitor's address header go to the gateway.
- **Storage:** state is in memory and a restart clears it.
- **Tests:** `pytest -q` covers blocks for leaks, made-up numbers and lost answers, the permission filter, quarantine, canary, rollback, the quota and the rejection of live text.
- **Not included:** loading real models, sign-in, or your own documents.
