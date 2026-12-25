# CI Workload Engagement Kit

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://ci-workload-engagement-kit.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A customer's software builds are slow or costly, and someone has to agree what will be
done about it before work starts. This app reads their build history, finds the gaps,
writes the exit criteria and checks the proposed setup.

**Live demo: [ci-workload-engagement-kit.demo.tanglement.ai](https://ci-workload-engagement-kit.demo.tanglement.ai)**

All three customers and their build histories are invented.

![A customer's gaps, exit criteria and before and after figures](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/ci-workload-engagement-kit/docs/main.webp)

## Try it

1. Once the page has loaded, press **1. Clean customer: gaps, scope, files that pass**. You get the gaps, some with sample runs, the exit criteria, and monthly compute falling from $3,917 to $726 in the replay.
2. Lower down, press **Add arm64 runners**. It comes back as a change request of 24 extra hours.
3. Press **2. Broken integration: diagnose, then fix**. The files are not ready. Press **Apply this fix in the simulation and re-run** and they become ready.
4. Press **3. Nothing to build: decline**. The app advises against the work.
5. Pick a reader and press **Write** for a short scope statement. Then open **Eval**.

## Screens

| Screen | What it does |
|---|---|
| Scope an engagement | Gaps, criteria, estimate, risks, generated files, checks, diagnosis, new asks and the statement |
| Eval | Labelled scenarios, ask routing and precision and recall per cause |

## How the AI is kept honest

- **Code decides the figures and the verdict.** It computes the gaps, estimate, readiness and verdict. With a gateway, the model is sent a short summary and asked for at most three sentences, and its text can still argue otherwise. The estimate rests on assumed constants, not measurements.
- **A reply with an unknown run of plain digits is replaced.** Each run must appear in the facts, so a new number built from known runs passes. Once trimmed, the reply must be 600 characters or fewer, or a template is shown. A number written in words passes, and so does a wrong sentence built from the right numbers.
- **Files are ready only when every agreed criterion passes.** One criterion is that the validator reads the generated YAML back and reports no cause. Its checks of queues, tools, secrets, artifacts, timeouts and quotas cover the pipelines that get a file. A pipeline with no gap gets none. The files have not been run on a real CI service.
- **A replay whose p95 build time drifts from history blocks the files.** The replayed p95 of each pipeline must be within 5% of the recorded one, though accepting a history refresh replaces the record with the replay. Single build times are not compared. The sample histories were made by the same replay model, so they match by construction.
- **New asks are sorted by rules.** No model sorts them. Wording misleads them: a request to speed up "the training job queue" is routed out as training.

![A broken setup with its failing checks and proposed fix](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/ci-workload-engagement-kit/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser: one static page] --> A[FastAPI app]
  D[Generated histories] --> E[Replay and rules]
  A --> E
  E --> Y[Pipeline and queue YAML]
  Y --> V[Validator]
  A --> M[Statement and number check]
  M -->|optional| G[LLM gateway]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11 or newer, FastAPI, uvicorn, Pydantic |
| Files | PyYAML for the pipeline and queue files |
| AI | Optional chat completions gateway, set with `LLM_GATEWAY_URL` |
| State | In memory, no database |
| Screen | One static HTML page with inline script |
| Tests | pytest with the FastAPI test client |

## Run it

Needs Python 3.11 or newer. No keys and no database. From this folder:

```bash
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest
uvicorn ciengage.api:app --port 8000
```

Then open http://localhost:8000. `python3 -m ciengage.evaluate` rewrites `eval-report.md` and fails if the gate fails.

## Technical details

- **Privacy:** when a gateway is set, the statement facts, including the customer name, go to it with the visitor's address from the request. No API key or model name is sent. An HTTP error or unreachable gateway gives the template. A broken or unexpectedly shaped reply can fail the request.
- **Gaps:** queue starvation, a long serial step, whole-pipeline retry waste and an idle fixed pool.
- **Replay:** on each queue, agents are given to steps in the order the steps become ready, over a 30 day window of runs. A cold start can let a later step begin first. Priorities and dependencies between pipelines are ignored.
- **Effort:** a fixed rule of hours, not a prediction.
- **Evaluation:** 14 scenarios, ten of them with faults injected by hand. It checks the logic on known cases, not real customers.
- **Not included:** a connection to any CI service.
