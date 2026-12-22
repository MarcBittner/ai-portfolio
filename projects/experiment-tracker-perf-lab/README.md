# experiment-tracker-perf-lab

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://experiment-tracker-perf-lab-demo.tanglement.dev

![a failed regression check with latency per run and the slow database span](docs/screenshot.png)

A team that tracks machine learning experiments needs to know whether a code change made its service slower, or whether the timing just wobbled. This demo load-tests a change against the current version, gives a pass or fail, shows where the time went and blocks the merge when it should. The service and its data are invented; the timings are measured live.

## Try it
1. Press **1. A refactor: should it pass?** The verdict is normally **PASS**: the difference is inside the run-to-run noise.
2. Press **2. A migration drops an index**. The verdict is **FAIL**, latency is many times higher, and the trace puts most of the request in `db.query`.
3. Press **3. Writes commit per point**. **FAIL** again, this time with the time in `db.write`.
4. Press **4. Scaling sweep** to see latency and throughput from 1 to 16 concurrent clients, and where latency more than doubles.
5. Press **5. CI job, metrics, dashboard** for the pipeline job that runs the check, the exported metrics and the dashboard panels.

## Why it is built this way
- Old and new versions run in alternating repetitions on the same machine, so drift affects both.
- A change fails only if it is both large (at least 20%) and well outside the noise (at least three noise widths). Smaller moves ask for a rerun.
- A failing run comes with a trace, so the verdict names a cause.
- The check is a command that exits 1 on a regression, so any pipeline can run it.

## Technical details
- Python 3.11, FastAPI, OpenTelemetry SDK, in-memory SQLite, one static page. No model and no external service.
- `bench.py` runs the load, `stats.py` the percentiles and verdict rule, `tracing.py` the spans, `metrics.py` the Prometheus output at `/metrics`, `cli.py` the pipeline command.
- `ops/` holds the pipeline job and dashboard definition. They are examples and do not run from this repository.
- Tests: pytest on the statistics, the verdict rule, the query plan, a real A/B run, traces and the command, run in CI.
- Not included: load from more than one machine, stored history, a running Prometheus or Grafana.

```sh
docker build -t experiment-tracker-perf-lab . && docker run -p 8080:8080 experiment-tracker-perf-lab
```
