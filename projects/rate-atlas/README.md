# rate-atlas

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](LICENSE)
[![Python 3.11+](https://img.shields.io/badge/python-3.11+-blue.svg)](https://www.python.org)
[![Ruff](https://img.shields.io/badge/lint-ruff-261230.svg)](https://github.com/astral-sh/ruff)

![rate-atlas](docs/screenshot.png)

Normalizes inconsistent hospital price-transparency files into one model and answers what a procedure costs across payers and hospitals, with per-code outlier detection.

**Live:** https://rate-atlas-6gd3.onrender.com (free instance; the first load can take ~30–50 s to wake). Synthetic sample data; also runs on your own data.

## Try this

1. Open the live demo and compare a billing code across payers and hospitals.
2. Note the outlier flags on the comparison.
3. Ingest a file in an unknown column layout via `POST /normalize/assist`: the LLM proposes the column mapping, code applies it.

## Architecture

- Three shape adapters (nested JSON, flat JSON, pipe-delimited CSV) map to one canonical record.
- SQLite (stdlib) indexed by billing code stands in for Postgres: same schema and queries.
- `GET /compare/{code}` computes comparisons and outliers deterministically.
- **LLM proposes, code performs:** unknown columns are mapped by a model, then ingested deterministically.
- Routing Anthropic/OpenAI → Ollama → OpenRouter → deterministic synonym matcher.
- FastAPI + static UI; offline, no secrets.

## Run locally

```bash
cd projects/rate-atlas
./run.sh setup
./run.sh serve   # http://127.0.0.1:8014
./run.sh test
```

## Tests

59 test functions (`tests/`); run on CI by [projects-ci](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml).

## More

Full reference (API, data model, routing, evals, deploy, env): [docs/DETAILS.md](docs/DETAILS.md). Specs: [docs/spec](docs/spec/).

Part of the [ai-portfolio](https://github.com/MarcBittner/ai-portfolio).
