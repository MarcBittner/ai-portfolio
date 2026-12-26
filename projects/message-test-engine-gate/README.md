# Message test engine gate

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://message-test-engine-gate-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![NumPy](https://img.shields.io/badge/NumPy-013243?logo=numpy&logoColor=white)](https://numpy.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![Vue](https://img.shields.io/badge/Vue-4FC08D?logo=vuedotjs&logoColor=white)](https://vuejs.org/)

A campaign shows people different videos and measures which one moved opinion. The engine behind
that answer gets rewritten to run faster, and a small mistake can turn chance into a winner. This
app is for the engineers who release it: it checks a new build and says what would go wrong.

**Live demo: [message-test-engine-gate-demo.tanglement.dev](https://message-test-engine-gate-demo.tanglement.dev)**

The videos, people and scores are invented.

![Builds waiting for release, the four checks, and what production says](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/message-test-engine-gate/docs/screenshot.png)

## Try it

1. **Faster draws** is selected. Press **Check this build**. It is blocked: three workers give another result than one, because they repeated each other's random draws. Some interval ends move by over half a point.
2. Select **Append results** and press **Check this build**. It is blocked by the killed worker: one chunk was stored twice, so 2,050 draws were counted, not 2,000.
3. Select **Plain 95% intervals** and check it. It is blocked: 64 of 100 tests without an effect got a call, and production gets 3 on the same tests. Four calls would change.
4. Select **Batched solve** and check it. It passes the four checks and shows its processor time next to production and the notebook.
5. Under "Run a job yourself", press **Run job** with **Kill a worker mid-job** ticked. The framed chunk was taken twice. Untick it and run again: the fingerprint is the same.

## What it does

| Part | What it does |
|---|---|
| May this build go to production? | Five candidate builds, four checks, and the calls a release would change |
| What production says about this test | Lift and interval for each video and group, with a call |
| Run a job yourself | Choose the build, the number of workers and a kill, and compare fingerprints |
| Use your own test | A CSV, one row per person |

## Why it is built this way

- **Random draws belong to the chunk, not to the worker.** Each chunk makes its own stream from the seed and its number, so it does not matter who runs it. The limit: another processor or NumPy version may change the last digits and so the fingerprint.
- **A repeated chunk is stored once.** Result and "done" are one commit, keyed by chunk. If a worker dies, its 3-second lease runs out and another takes over. The limit: the queue is one SQLite file on one machine.
- **The fast code is held against slow code.** The same 50 draws go through the new build and through one least-squares fit per draw and group. The largest difference may be one millionth of a point. The limit: this covers one chunk of 40.
- **The error rate is measured.** The check shuffles who saw which video 100 times, so no effect is left, and counts how often the build still calls one. Above 11, production gets the same tests, and the build is blocked if it calls over 5 more. The limit: 100 tests catch a large fault only. The method itself aims for 5% and is above it: 73 of 1,000 shuffles of the sample got a call, and more do in small groups.

![A build blocked for calling false winners](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/message-test-engine-gate/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  B[Vue page] --> A[FastAPI]
  A --> J[jobs.py: one job at a time]
  J --> R[runner.py: starts workers, runs the checks]
  R --> Q[(SQLite queue with leases)]
  W1[Worker process] --> Q
  W2[Worker process] --> Q
  W1 --> E[builds.py: estimator in NumPy]
  W2 --> E
```

## Stack

| Layer | Choice |
|---|---|
| Estimator | Python 3.11, NumPy |
| API and jobs | FastAPI, Uvicorn, Pydantic, worker processes, SQLite |
| Page | Vue, TypeScript, Vite |
| Tests | pytest, Vitest, ruff |
| Container | Docker |

## Run it

Needs Python 3.11 and Node 22, on Linux or macOS.

```bash
cd projects/message-test-engine-gate
python3 -m venv .venv
. .venv/bin/activate
pip install -e ".[dev]"
cd web
npm ci
npm run build
npm test
cd ..
pytest
python -m uvicorn enginegate.main:app --port 8080
```

Then open http://localhost:8080.

## Technical details

- **Method:** a weighted regression of the later score on the video and the earlier score, once per group. Uncertainty comes from 2,000 Bayesian bootstrap draws. One joint interval covers all comparisons, to hold back false winners when there are many groups.
- **The builds:** all five are real code in `builds.py`, and four carry a planted fault.
- **The kill:** the worker sends itself `SIGKILL` after computing chunk 17 (counted from 0) and before the queue hears of it.
- **Your file:** up to 8,000 rows, 10 videos and 8 groups. A video needs 15 people in a group, or the group is left out. The rows are held in memory and in a temporary folder during the job, then removed.
- **Times:** processor time of the serving machine, best of three.
- **Shared use:** jobs run one after another, and up to six wait. A restart loses them.
- **Tests:** lifts and intervals worked out by hand, the lease, the killed worker, each faulty build against its own check, a sound build on small groups, and broken files.
- **Not included:** a queue across machines, sign-in, and uploading your own build.
