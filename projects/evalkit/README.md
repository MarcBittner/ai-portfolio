# evalkit

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](LICENSE)
[![Python 3.11+](https://img.shields.io/badge/python-3.11+-blue.svg)](https://www.python.org)
[![Ruff](https://img.shields.io/badge/lint-ruff-261230.svg)](https://github.com/astral-sh/ruff)

![evalkit](docs/screenshot.png)

A deterministic, offline-first LLM evaluation toolkit: layered metrics, aggregation, threshold gating and run comparison, as a library, API and web UI.

**Live:** https://evalkit-1rhn.onrender.com (free instance; the first load can take ~30–50 s to wake). Synthetic sample data; also runs on your own data.

## Try this

1. Open the live demo and score the sample pairs.
2. Set per-metric thresholds and read the gate result.
3. Compare two runs.

## Architecture

- Metrics: exact-match, contains, token-F1, semantic similarity, refusal agreement, optional LLM judge.
- Stdlib-only core: every score is byte-for-byte reproducible.
- Gate freezes a release on a named metric, not a blended score.
- **Python 3.11 + FastAPI**, static UI.

## Run locally

```bash
cd projects/evalkit
./run.sh setup
./run.sh demo        # offline, no keys
./run.sh serve       # http://127.0.0.1:8002
./run.sh test
```

## Tests

pytest suite in `tests/`; run on CI by [projects-ci](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml).

## More

Full reference (architecture, design decisions, API, evals, deploy, env): [docs/DETAILS.md](docs/DETAILS.md).

Part of the [ai-portfolio](https://github.com/MarcBittner/ai-portfolio).
