# experiment-tracker-perf-lab

[![ci](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

A performance lab for an experiment-tracking service. It load-tests a code change against main, says whether the slowdown is real or just noise, shows where the time went, and blocks the merge in CI when it should.

**Live:** https://experiment-tracker-perf-lab.demo.tanglement.ai. The service under test is a small made-up metric store (log training points, read a series). Every timing on the page is measured live on the host, not canned.

## Try this (about 3 minutes)

1. **A refactor: should it pass?** Same behaviour, new code. Verdict PASS: the difference is inside the run-to-run noise.
2. **A migration drops an index.** Five interleaved A/B runs: p95 goes up by several hundred percent, far outside the noise. The verdict is FAIL, and a traced request shows most of the time in `db.query`, with the fix named.
3. **Writes commit per point.** A different regression, on the write path. The trace points at `db.write`.
4. **Scaling sweep.** Concurrency 1 to 16 on main: latency and throughput per level, and the point where p95 more than doubles.
5. **CI job, metrics, dashboard.** The GitHub Actions job that runs the gate, the Prometheus metrics the runs expose, and the Grafana panels that chart them.

## Why it is built this way

- **Compare against main in the same run.** Candidate and main are measured in alternating repetitions on the same host, so drift on the machine hits both.
- **Large and outside the noise.** A change fails only if the median p95 moves by at least 20% and by at least three noise widths (scaled MAD of main's runs). Smaller moves are "rerun", not failures.
- **A verdict comes with a cause.** The failing run is followed by one OpenTelemetry trace of the candidate, and the conclusion names the dominant span.
- **The gate is a command.** `python -m perflab.cli --candidate <variant>` exits 1 on a regression, so CI runs it as a step.
- **Works offline.** No model and no external service.

## Run locally

```bash
pip install -e ".[dev]"
PYTHONPATH=src uvicorn perflab.api:app --port 8080
python -m perflab.cli --candidate dropped-index   # exit code 1
pytest
```

## Technical details

- Python 3.11, FastAPI, pydantic, OpenTelemetry SDK; one static page, no database to run, no build step. `GET /health`, serves on `$PORT`.
- `store.py`: in-memory SQLite points table (40 runs x 4 metrics x 300 steps) with four variants: `main`, `dropped-index`, `rowwise-ingest`, `refactor-only`.
- `bench.py`: 160-operation mix (80% series reads, 20% 20-point writes) per repetition; `ab` interleaves repetitions; `sweep` runs 1, 2, 4, 8, 16 threads against one shared connection.
- `stats.py`: linear-interpolated percentiles, median, scaled MAD, the verdict rule (fail: change at least 20% and z at least 3; inconclusive: change at least 5% with z under 3; faster: the mirror of fail), and the sweep knee.
- `tracing.py`: one request with `auth.check`, `db.query` or `db.write`, and `serialize` spans, exported into memory by the OpenTelemetry SDK. Tracing is kept out of the timed runs.
- `metrics.py`: Prometheus text exposition (cumulative histogram buckets per variant) at `GET /metrics`. `ops/perf-gate.yml` and `ops/grafana-dashboard.json` are the CI job and the dashboard.
- Runs are serialized by a lock so two visitors do not distort each other's numbers; a second request waits up to 30 s.
- Tests cover the statistics, the verdict rule, the query plan before and after the index drop, a real A/B run, the trace shape, the metrics format, the API and the CLI exit code.
