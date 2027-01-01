# Retry storm rehearsal: will the service come back?

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://retry-storm-rehearsal-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![React 18](https://img.shields.io/badge/React-18-61DAFB?logo=react&logoColor=black)](https://react.dev/)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)

Some outages go on after their cause is fixed. Callers keep trying again, and the service spends its time on
calls nobody waits for. This tool reads the Kubernetes and Istio files of one call chain and replays a short failure.
It shows the on-call engineer if the service recovers, what ends the outage, and which YAML lines prevent the next one.

**Live demo: [retry-storm-rehearsal-demo.tanglement.dev](https://retry-storm-rehearsal-demo.tanglement.dev)**

The services, load and prices in the sample are invented. The comparison run on real software is measured.

![The sample failure: 45 seconds of slowness and no recovery](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/retry-storm-rehearsal/docs/screenshot.png)

## Try it

1. Press **Reset sample data**. A pool slowed down for 45 seconds stays down afterwards. One request can make 27 calls.
2. Press **Compare ways to end it**. Waiting, a rolling restart and scaling out do not help. **Stop all pods, then start them** loses the fewest requests.
3. Press **Find the lasting fix**. **Limit calls in flight** is recommended, with its YAML change. Fewer retries at the edge alone do not help.
4. Press **Apply and replay**. The page turns green: the same failure now ends when its cause ends.
5. Change **Requests per second** or paste your own files under **Manifests**, then press **Replay this failure**.

## What it does

| Part | What it does |
|---|---|
| The failure | Answered requests and calls over time, and the tries of each layer with the file they come from |
| End it now | Five actions from the same moment: result, lost requests, and the command or patch to copy |
| Prevent the next one | Up to four changes, each replayed: result, lost requests, monthly cost, and the YAML difference |
| Your system | The failure, the facts no manifest holds, and the manifests |
| Does the replay tell the truth? | The sample replay beside a run on Envoy and gunicorn |

## Why it is built this way

- **It replays calls instead of using a formula.** Each request, try, timeout and abandoned call is an event. The limit: load is scaled down, arrivals are even, and a call takes its average time.
- **The replay was compared with real software.** The sample ran on Envoy 1.36.2 and gunicorn 27.0.1, with and without the limit. A test holds the replay within 30 requests a second of the run with the limit. The limit: two runs of one sample at 1/32 of the load.
- **It follows the proxy's small print.** In the replay a refusal by the proxy's own limit is not retried, the timer of a try starts with a connection, and a shed route loses its retries. The limit: it was written from the Envoy and Istio sources of January 2027.
- **Advice is a replay result.** An action counts as working when under 1% of the last 30 seconds' requests fail. The limit: it searches a fixed list of actions and steps, so a better one may exist.

![The recommended limit, its YAML change and the same failure replayed](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/retry-storm-rehearsal/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  B[React page] --> A[FastAPI, main.py]
  C[Pipeline check, cli.py] --> V
  A --> V[advice.py]
  V --> M[manifests.py: read and patch YAML]
  V --> E[engine.py: replay]
  R[measured.json: real run] --> A
```

## Stack

| Layer | Choice |
|---|---|
| Page | React 18, TypeScript, Vite |
| Service | Python 3.11, FastAPI, Uvicorn, Pydantic, PyYAML |
| Data | In memory only |
| Tests | pytest, Vitest, ruff |
| Container | Docker |

## Run it

Needs Python 3.11 and Node 22.

```bash
cd projects/retry-storm-rehearsal
python3 -m venv .venv
. .venv/bin/activate
pip install -e ".[dev]"
cd web
npm ci
npm run build
npm test
cd ..
pytest
retrystorm src/retrystorm/sample.yaml --rate 10 --service-ms 80
uvicorn retrystorm.main:app --port 8080
```

Then open http://localhost:8080. The `retrystorm` command is made for a pipeline: it exits with 1 when the service does not come back.

## Technical details

- **Privacy:** pasted manifests are not written to disk. Answers to recent requests stay in memory until the app stops. Remove secrets before you paste.
- **Limits:** 64 KB of YAML, five services in a chain, and a cap on the events of one answer.
- **Data:** capacity is pods × workers × threads ÷ the time of one call. Other servers than gunicorn need **One pod handles at once**.
- **Assumptions:** the pods finish a call after its caller has left, and share one queue. Services in between pass errors on.
- **Left out:** liveness probes, outlier detection and autoscaler timing, because their effect depends on cluster settings the files do not hold.
- **Main choice:** an event replay. A queueing formula would be faster, but it does not show a path into the outage and out of it.
- **Tests:** hand-worked cases for capacity, tries, backlog and limits, and patches that are read back.
- **Measured run:** `measure/real_stack.py` repeats it with an Envoy binary and gunicorn.
- **At ten times the size:** replays move to a job queue with workers, and answers to a shared cache.
- **Personal data:** none is asked for. Whoever hosts it decides where it runs and answers for what is pasted.
