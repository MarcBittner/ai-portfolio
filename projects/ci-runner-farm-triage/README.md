# Self-hosted CI runner farm triage

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://ci-runner-farm-triage.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

Your build jobs run on your own machines, and they are queuing and failing. This app reads a
day of jobs, groups the failures and delays by cause, proposes a configuration change for
each and shows how much of the farm it would touch.

**Live demo: [ci-runner-farm-triage.demo.tanglement.ai](https://ci-runner-farm-triage.demo.tanglement.ai)**

The farm, its runners and its jobs are invented. No real system is touched.

![Farm metrics and findings after analysis](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/ci-runner-farm-triage/docs/main.webp)

## Try it

1. On a freshly started server, press **Analyze runner farm**. You see success rate, cache use, queue wait and five root causes.
2. On the cache finding, tick **simulate a wrong model answer** and press **Explain**. The wrong text is caught and the built-in text is shown.
3. Open **Proposed change** on that finding. Press **Approve**, then **Run simulated apply**. The projected cache figure rises.
4. On the queue finding, press **Approve** for the whole pool. It is refused, and a four-runner canary is offered.
5. Open **Handover** and press **Write handover note**, then open **Eval**.

## What it does

| Part | What it does |
|---|---|
| Console | Metrics, findings with explanations, proposed changes and decisions |
| Farm | Pool table and one tile for each of 24 runners |
| Handover | A text note built from the analysis |
| Eval | Scores the analysis on farms with planted problems |
| Audit and ops | Audit log, counters and whether a model server is set |

## How the AI is kept honest

- **Code finds and sizes the problems.** Groups, counts and minutes are computed from the jobs. The model only words one finding at a time.
- **Model text gets a narrow check.** The digits, lowercase runner ids and `docker-build` or `k8s-test` names it states must be in the facts, and it must contain one of a few letter patterns for the cause. Numbers spelled out pass, and so does a wrong `integration` or `deploy` pool name.
- **The server enforces the size limit.** Approving a change over 25% of runners is refused. The canary takes the first four runners; nothing tests that it worked.
- **Apply needs approval and is simulated.** The projected figures are an assumption, not a measurement.
- **Small clusters are not findings.** An error needs at least five jobs and 60% of a pool, repository or runner. A failed job that no finding covers is counted as transient.

![A blocked change and its canary](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/ci-runner-farm-triage/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI api.py]
  A --> E[engine.py]
  E --> N[analyse.py]
  E --> P[plan.py]
  E --> S[store.py: state and audit]
  E -->|optional| M[model.py] --> G[Chat completions server]
  E --> V[verify.py]
  N --> F[farm.py: generated jobs]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11 or newer, FastAPI, Pydantic, Uvicorn |
| Page | One static HTML file with inline scripts |
| Data | Generated from a fixed seed; state held in memory |
| AI | Optional chat completions server |
| Tests | pytest, Ruff, and the offline eval |

## Run it

Needs Python 3.11 or newer. From the repository root:

```bash
cd projects/ci-runner-farm-triage
python3 -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
python -m pytest -q
python -m runnerfarm.evaluate
uvicorn runnerfarm.api:app --port 8080
```

Then open http://localhost:8080. Set `LLM_GATEWAY_URL` first for model wording.

## Technical details

- **Shared state:** proposals and the audit log are held in memory and shared by all visitors. A change that someone applied stays applied until restart.
- **Rules:** a cache finding needs a hit rate under 50% and 30 points below the median of other pools. A queue finding needs a p95 wait over 15 minutes and twice their median.
- **Model call:** `POST` to `/v1/chat/completions` under `LLM_GATEWAY_URL`, with no API key and no model name. It sends the finding's facts and cause. The `x-visitor-id` header carries the first `X-Forwarded-For` value when that header is sent, else the client address.
- **Fallback:** with no server set, or a reply marked `offline`, you see the built-in text. An HTTP 500 or a refused connection does too. Some odd replies, such as null content, are not handled.
- **Eval:** development and held-out seeds, farms with no planted problem and corrupted model texts. One author wrote both the problems and the analysis, so it does not show how unplanted faults are handled.
- **Not included:** real metrics or job logs, Puppet or cluster access, sign-in.
