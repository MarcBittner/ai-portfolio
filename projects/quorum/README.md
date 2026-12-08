# quorum

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](LICENSE)
[![Python 3.11+](https://img.shields.io/badge/python-3.11+-blue.svg)](https://www.python.org)
[![Ruff](https://img.shields.io/badge/lint-ruff-261230.svg)](https://github.com/astral-sh/ruff)

![quorum](docs/screenshot.png)

A vendor-neutral, governed multi-agent orchestration framework: a declarative workflow DAG with redaction, tamper-evident audit and per-step cost and latency on every agent call.

**Live:** https://quorum-nomy.onrender.com (free instance; the first load can take ~30–50 s to wake). Synthetic sample data; also runs on your own data.

## Try this

1. Open the live demo and run the contract-review workflow.
2. Read the per-step trace with provider, latency and cost.
3. Run the second workflow, policy-qa, on the same engine.

## Architecture

- Workflow spec is a DAG of agents with role, prompt and JSON output contract.
- Governance is in the orchestrator: redaction before the model and before logs.
- Same workflow runs on any provider or fully offline.
- **Python 3.11 + FastAPI**, web UI.

## Run locally

```bash
cd projects/quorum
./run.sh setup
./run.sh demo        # offline, no keys
./run.sh serve       # http://127.0.0.1:8021
./run.sh test
```

## Tests

pytest suite in `tests/`; run on CI by [projects-ci](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml).

## More

Full reference (architecture, design decisions, API, evals, deploy, env): [docs/DETAILS.md](docs/DETAILS.md).

Part of the [ai-portfolio](https://github.com/MarcBittner/ai-portfolio).
