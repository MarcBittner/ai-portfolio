# synth-data

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](LICENSE)
[![Python 3.11+](https://img.shields.io/badge/python-3.11%2B-blue)](https://www.python.org/)
[![Ruff](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/astral-sh/ruff/main/assets/badge/v2.json)](https://github.com/astral-sh/ruff)

![synth-data](docs/screenshot.png)

Deterministic, PII-free synthetic dataset generation: pick a schema or preset, a row count and a seed, and get reproducible rows as JSON or CSV.

**Live:** https://synth-data-w82w.onrender.com (free instance; the first load can take ~30–50 s to wake). Synthetic sample data; also runs on your own data.

## Try this

1. Open the live demo and pick a preset.
2. Set a seed and row count and generate.
3. Download CSV and regenerate with the same seed.

## Architecture

- 15 seeded typed generators; contact types are safe by construction (reserved domains and phone ranges).
- Seeded RNG: same seed, same rows.
- Optional `llm` field type for free text, outside the PII-free guarantee.
- **Python 3.11 + FastAPI**, zero-build UI.

## Run locally

```bash
cd projects/synth-data
./run.sh setup
./run.sh demo        # offline, no keys
./run.sh serve       # http://127.0.0.1:8006
./run.sh test
```

## Tests

pytest suite in `tests/`; run on CI by [projects-ci](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml).

## More

Full reference (architecture, design decisions, API, evals, deploy, env): [docs/DETAILS.md](docs/DETAILS.md).

Part of the [ai-portfolio](https://github.com/MarcBittner/ai-portfolio).
