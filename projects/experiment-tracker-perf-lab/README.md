# Performance regression lab for experiment tracking

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://experiment-tracker-perf-lab-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)](https://www.sqlite.org/)

Teams that track machine learning experiments need to know whether a code change slowed their
service or the timing just wobbled. This app load-tests a change against the current code,
gives a verdict and, for a run that fails on the page, shows where one request spent its time.

**Live demo: [experiment-tracker-perf-lab-demo.tanglement.dev](https://experiment-tracker-perf-lab-demo.tanglement.dev)**

The service and its data are invented. The timings are measured while you watch.

![A failed comparison with latency per repetition and the slow database span](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/experiment-tracker-perf-lab/docs/main.webp)

## Try it

1. Press **1. A refactor: should it pass?** The verdict comes from live timing, so it can differ from run to run.
2. Press **2. A migration drops an index**. The verdict is fail, latency is many times higher, and the trace puts most of the request in `db.query`.
3. Press **3. Writes commit per point**. It fails again, this time with the time in `db.write`.
4. Press **4. Scaling sweep** to see latency and throughput from 1 to 16 concurrent clients.
5. Press **5. CI job, metrics, dashboard** for an example pipeline job, the metrics lines and the dashboard panel queries.

## What it does

| Part | What it does |
|---|---|
| Comparison | Runs the current code against a candidate change, and reports p95 latency |
| Trace | For a run that fails on the page, shows the spans of one traced request |
| Scaling sweep | Latency and throughput at five concurrency levels; the button sweeps the current code |
| CI job | An example workflow file for the check |
| Metrics | A latency histogram at `/metrics`, in Prometheus text format, holding the latest server comparison of each variant |
| CLI | A comparison from a terminal, with an exit code |

## Why it is built this way

- **Old and new take turns.** Each repetition runs both on the same machine and swaps which goes first, so slow drift reaches both. The limit: these are very short operations, so a busy host can still move a result.
- **A change fails only when it is large and outside the noise.** The verdict weighs the change in median p95 against the noise. The noise is the spread of the current code's repetitions, with a floor of 2%. The limit: a perfectly steady 15% rise passes.
- **A failed comparison on the page comes with a trace.** It is the median of five traced requests by total time, and the page names its slowest step. The limit: the explanation sentence is written in advance for each candidate, not worked out from the trace.
- **The check is a command.** `python -m perflab.cli --candidate dropped-index` exits 1 when the verdict is fail, so a pipeline can stop on it. The limit: a result that asks for a rerun exits 0.

![A scaling sweep over rising concurrency](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/experiment-tracker-perf-lab/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  C[cli.py] --> L
  A --> L[bench.py: load runs]
  L --> S[store.py: SQLite in memory]
  L --> V[stats.py: verdict]
  A --> T[tracing.py: OpenTelemetry spans]
  T --> S
  A --> M[metrics.py]
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11 or newer, FastAPI, Pydantic, Uvicorn |
| Service under test | SQLite in memory |
| Tracing | OpenTelemetry SDK, kept in memory |
| Page | One static HTML file with an inline script |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer. Run from this folder. The second command from the end is meant to exit 1.

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
pytest -q
python -m perflab.cli --candidate dropped-index
uvicorn perflab.api:app --port 8080
```

Then open http://localhost:8080.

## Technical details

- **Workload:** each repetition runs 160 operations on each side, about 80% series reads and 20% writes of 20 points. The page uses five repetitions. A comparison gives each side a store that starts with 48,000 points and reuses it across repetitions.
- **Verdicts:** fail, faster, pass, or inconclusive. A rise of 5% or more that is under three noise widths is inconclusive.
- **Limits:** load comes from one process on the same machine as the store. There is no stored history.
- **Privacy:** there is no login and the page takes no typed input. The latest comparison of each variant run through the server is summarised at `/metrics`.
- **Example files:** the workflow and dashboard under `ops/` are read by the page. This repository does not run them.
- **Sharing the host:** inside the server, comparisons and sweeps run one at a time.
- **Tests:** percentiles, the verdict rule, the query plan, a real comparison, traces, metrics, the sweep's doubling point, an unknown candidate and the command.
- **Not included:** a running Prometheus or Grafana, or any call to a model.
