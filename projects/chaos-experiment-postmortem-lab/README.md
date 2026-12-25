# Chaos Experiment and Postmortem Lab

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://chaos-experiment-postmortem-lab.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

Teams that run online services need to know what breaks when one part fails. This app
breaks a small pretend service on purpose, shows how much damage follows, tries fixes,
and drafts a write-up that describes systems rather than blaming people.

**Live demo: [chaos-experiment-postmortem-lab.demo.tanglement.ai](https://chaos-experiment-postmortem-lab.demo.tanglement.ai)**

The service and its traffic are invented, and each result is simulated, not measured.

![A cache failure that violates the objective, with the error chart and suggested fixes](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/chaos-experiment-postmortem-lab/docs/main.webp)

## Try it

1. In the experiments table, click "pod_kill-session-cache" and press **Run experiment**. Losing an optional cache breaks the objective: success falls to 75.7% during the fault.
2. Press **Draft postmortem** for the timeline, contributing factors and action items. Press **AI note** for two short summaries, each with a source line.
3. Press **Apply** under the first suggested fix. The same experiment now holds.
4. Click "partition-onprem-link", press **Run experiment**, then **Apply**. It still fails, and a second fix appears. Press **Apply** again and it holds.
5. Open **Experiment as code (GitOps manifest and abort rule)** to read the manifest. Press **Reset fixes** to start over.

## What it does

| Part of the page | What it shows |
|---|---|
| Service map and objectives | Six services, their zones, how each one retries, and the success and latency targets |
| Experiments | Pod kill, added latency, CPU stress, zone loss and a cut link to the data center, ranked by budget burned |
| Run | The result, an error chart, suggested fixes, the manifest, the postmortem draft and the AI note |
| Self-check | Known-answer checks on the simulator and their pass or fail |

## How the AI is kept honest

- **The simulator produces the numbers, not the model.** Code works out success rate, p99 latency and error budget from replicas, retries, timeouts and worker limits. The model is only asked to phrase facts from that run. It is a toy model, so the numbers do not predict a real system.
- **A reply is checked against those facts.** Each run of digits in it must appear in the facts, it must pass a blame word list, and it must be 600 characters or fewer. Otherwise the plain template is shown and labelled. This does not check meaning: a number written in words passes.
- **A fix is simulated before it is offered.** On a failing run, each built-in fix not yet applied is simulated on top of the applied ones. It cannot propose anything outside those four.
- **The abort rule stops a bad experiment.** In the simulation, the fault is removed after two minutes above a 14.4x burn rate. The rule watches errors only, so a run that is slow but succeeds runs its full window.

![The same experiment holding after the fix is applied](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/chaos-experiment-postmortem-lab/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser: one static page] --> A[FastAPI app]
  A --> L[Experiment list and fixes]
  L --> S[Simulator]
  A --> P[Postmortem and manifest]
  A --> N[Note check]
  N -->|optional| G[LLM gateway]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11 or newer, FastAPI, uvicorn, Pydantic |
| State | No database; applied fixes live in the open page |
| AI | Optional chat completions gateway, set with `LLM_GATEWAY_URL` |
| Screen | One static HTML page with inline script |
| Tests | pytest with the FastAPI test client |

## Run it

Needs Python 3.11 or newer. No keys and no database. From this folder:

```bash
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest
uvicorn chaoslab.api:app --port 8000
```

Then open http://localhost:8000. Without `LLM_GATEWAY_URL` the notes are templates built from the run.

## Technical details

- **Privacy:** when a gateway is set, the run's facts are sent to it, with an `x-visitor-id` header taken from the request.
- **Gateway:** the request carries no API key and no model name, so it needs a gateway that fills those in. If it is unreachable or answers with an HTTP error, the template is shown. A reply in an unexpected shape can fail the request. The source line comes from two extra reply fields; without them a model reply reads as offline.
- **Timeline:** 30 simulated minutes, with the fault planned from minute 10 to minute 20. Recovery takes longer after a retry storm, which is a modelling assumption.
- **Fixes:** a circuit breaker on the cache calls, a second cache replica, a second signing agent and a cloud read replica. The two added latency experiments get no fix.
- **Manifest:** written in the Chaos Mesh style, with the abort rule below it. It has not been applied to a real cluster.
- **Tests:** simulator, API and known-answer checks.
- **Not included:** real Kubernetes, request-level variance and replication lag between regions.
