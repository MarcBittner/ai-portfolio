# slo-kit

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](LICENSE)
[![Python 3.11+](https://img.shields.io/badge/python-3.11+-blue.svg)](https://www.python.org)
[![Ruff](https://img.shields.io/badge/lint-ruff-261230.svg)](https://github.com/astral-sh/ruff)

![slo-kit](docs/screenshot.png)

An instrumented reference service showing how to run dependable systems: RED metrics, SLIs/SLOs with error budget and burn rate, OpenTelemetry-style traces, an injectable incident, and an LLM incident summary.

**Live:** https://slo-kit-qx19.onrender.com (free instance; the first load can take ~30–50 s to wake). Synthetic sample data; also runs on your own data.

## Try this

1. Open the live demo and watch the steady-state SLO dashboard.
2. Inject an incident: the error budget burns and the burn-rate alert fires.
3. Call `POST /incident/summary` for the on-call summary and matching runbook steps; then watch recovery.

## Architecture

- Stdlib instrumentation core (RED counters, Prometheus exposition, OTel-style spans) with a tiny dependency surface.
- Deterministic simulated workload so the SLO math and burn/recover demo are reproducible.
- SLO computation reads a snapshot: SLI, error budget, multiwindow burn rate.
- **LLM narrates, code classifies severity** from SLO numbers; deterministic drafter fallback.
- Ops artifacts: Terraform burn-rate alerts, GitHub Actions pipeline with smoke gate, runbook.
- FastAPI + dashboard; offline, no secrets.

## Run locally

```bash
cd projects/slo-kit
./run.sh setup
./run.sh demo    # steady → incident → recovery
./run.sh serve   # http://127.0.0.1:8011
./run.sh test
```

## Tests

61 test functions (`tests/`); run on CI by [projects-ci](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml).

## More

Full reference (API, data model, routing, evals, deploy, env): [docs/DETAILS.md](docs/DETAILS.md). Specs: [docs/spec](docs/spec/).

Part of the [ai-portfolio](https://github.com/MarcBittner/ai-portfolio).
