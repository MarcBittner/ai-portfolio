# reconcile

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](LICENSE)
[![Python 3.11+](https://img.shields.io/badge/python-3.11+-blue.svg)](https://www.python.org)
[![Ruff](https://img.shields.io/badge/lint-ruff-261230.svg)](https://github.com/astral-sh/ruff)

![reconcile](docs/screenshot.png)

Document line-item reconciliation: extract line items, diff against a baseline contract and market rates, flag recoverable overcharges and queue money-path lines for human review.

**Live:** https://reconcile-75c4.onrender.com (free instance; the first load can take ~30–50 s to wake). Synthetic sample data; also runs on your own data.

## Try this

1. Open the live demo and reconcile the sample change order.
2. Read flagged lines with recoverable amounts.
3. Open the review queue and the eval.

## Architecture

- Extract, variance, review, eval, as one pipeline.
- Deterministic table parser offline; structured model output when a provider is set.
- Extraction accuracy is measured by an eval set.
- **Python 3.11 + FastAPI**, static UI.

## Run locally

```bash
cd projects/reconcile
./run.sh setup
./run.sh demo        # offline, no keys
./run.sh serve       # http://127.0.0.1:8009
./run.sh test
```

## Tests

pytest suite in `tests/`; run on CI by [projects-ci](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml).

## More

Full reference (architecture, design decisions, API, evals, deploy, env): [docs/DETAILS.md](docs/DETAILS.md).

Part of the [ai-portfolio](https://github.com/MarcBittner/ai-portfolio).
