# Document Routing Release Gate

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://doc-routing-release-gate-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![PyTorch](https://img.shields.io/badge/PyTorch-EE4C2C?logo=pytorch&logoColor=white)](https://pytorch.org/)

A company wants its incoming invoices, orders, contracts, claims and support requests filed
automatically. This app answers two questions for the team that builds it: which approach to
ship, and whether the next change makes things worse.

**Live demo: [doc-routing-release-gate-demo.tanglement.dev](https://doc-routing-release-gate-demo.tanglement.dev)**

All documents are invented. The test set is built from line templates, and some of it imitates poor scans.

![The approach comparison and note for the client](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/doc-routing-release-gate/docs/main.webp)

## Try it

1. Read the table under section 1. At the preset limits the small network is the one that meets them.
2. Set **Filed right, at least (%)** to 75 and press **Recommend approach**. All three approaches now meet the limits, and the note says which to ship.
3. In section 2, choose the rules edit in **Proposed change** and press **Run release check**. It reads **BLOCKED** and lists what got worse. Open **See documents it breaks**.
4. Choose **Switch to example lookup** and check again: better overall, still blocked, because invoices and claims get worse. **Switch to the small custom network** passes.
5. In section 3, choose the sample **Document that gives the system orders** and press **Route document**. All three approaches send it to a person.

## What it does

| Part | What it does |
|---|---|
| Choose the approach from the client's limits | Scores keyword rules, example lookup and a small network against accuracy, speed and compute cost, and writes a note |
| Test a change before it ships | Compares a proposed change with the keyword rules in use today |
| Route one document | Shows the masked text, the queue each approach picks and the time of each step |

## How the AI is kept honest

- **A change is judged per document type, not only on the average.** It is blocked if overall accuracy falls, one type falls by more than 2 points, or a probe document with orders does not reach a person. The limit: a change that passes can still break documents that were right before.
- **Scores come from a separate test set.** It has 200 generated documents. The limit: it is not unseen wording throughout. Some lines also appear in the training examples.
- **Some personal data is masked before a document is classified.** Patterns look for email addresses, card numbers, social security numbers and phone numbers. The limit: unusual forms are missed or only partly replaced, and names and street names stay.
- **The network runs without PyTorch.** It is trained with PyTorch and served as plain weights with NumPy. The limit: retraining needs the extra `train` install.

![A release check that blocks a change](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/doc-routing-release-gate/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[TypeScript page] --> A[FastAPI app]
  A --> E[evaluate.py: scoring, gate, routing]
  E --> G[guard.py: mask and screen]
  E --> M[methods.py: rules, lookup, network]
  M --> W[(model.npz weights)]
  T[train.py with PyTorch] --> W
  S[MCP server] --> E
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11 or newer, FastAPI, Pydantic, uvicorn |
| Classifiers | Keyword rules, a similar-example lookup, and a two-layer network in NumPy |
| Training | PyTorch, only for retraining |
| Page | TypeScript with no framework |
| Agent access | MCP server |
| Tests | pytest and the Node test runner |

## Run it

Needs Python 3.11 or newer and Node 22. Run these in the project folder. The page is built first.

```bash
cd web
npm ci
npm test
npm run build
cd ..
pip install -e ".[dev]"
pytest
uvicorn docgate.app:app --port 8080
```

Then open http://localhost:8080. The API description is at `/docs`.

## Technical details

- **Agent tools:** `python -m docgate.mcp_server` offers `route_document`, `compare_approaches` and `check_release`.
- **Hosted model:** `methods.py` also holds a `hosted` router that calls the Anthropic API. A test runs it against a fake transport. The app does not call it or score it.
- **Measures:** speed is timed on the server running the app. Compute cost assumes 0.04 dollars per CPU hour.
- **Privacy:** the app's code does not store submitted documents.
- **Not included:** reading image files, sign-in, storage, production monitoring.
