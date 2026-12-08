# burnrate

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](LICENSE)
[![Python 3.11+](https://img.shields.io/badge/python-3.11+-blue.svg)](https://www.python.org)
[![Ruff](https://img.shields.io/badge/lint-ruff-261230.svg)](https://github.com/astral-sh/ruff)

![burnrate](docs/screenshot.png)

A Flask service run the way an SRE runs it: RED metrics, SLOs with an error budget, and multiwindow burn-rate alerting as code, plus an LLM incident summary with deterministic severity.

**Live:** https://burnrate-grza.onrender.com (free instance; the first load can take ~30–50 s to wake). Synthetic sample data; also runs on your own data.

## Try this

1. Open the live demo dashboard.
2. Inject an incident and watch the error budget burn.
3. Request the incident summary and see the severity and runbook steps.

## Architecture

- Real `prometheus_client` exposition at `/metrics`.
- Fast burn pages, slow burn tickets: multiwindow policy in code.
- Background tasks over Redis, inline when Redis is absent.
- GitOps artifacts: ArgoCD app, k8s manifests, alert rules, smoke-gated rollback pipeline.

## Run locally

```bash
cd projects/burnrate
./run.sh setup
./run.sh demo        # offline, no keys
./run.sh serve       # http://127.0.0.1:8023
./run.sh test
```

## Tests

pytest suite in `tests/`; run on CI by [projects-ci](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml).

## More

Full reference (architecture, design decisions, API, evals, deploy, env): [docs/DETAILS.md](docs/DETAILS.md).

Part of the [ai-portfolio](https://github.com/MarcBittner/ai-portfolio).
