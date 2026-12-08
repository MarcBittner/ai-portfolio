# txn-ledger

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](LICENSE)
[![Python 3.11+](https://img.shields.io/badge/python-3.11+-blue.svg)](https://www.python.org)
[![Ruff](https://img.shields.io/badge/lint-ruff-261230.svg)](https://github.com/astral-sh/ruff)

![txn-ledger](docs/screenshot.png)

A high-volume contributions data service: synthetic donations, per-committee rollups, the query plan as a versioned artifact, and a guarded natural-language to SQL layer.

**Live:** https://txn-ledger-ad4r.onrender.com (free instance; the first load can take ~30–50 s to wake). Synthetic sample data; also runs on your own data.

## Try this

1. Open the live demo and read the rollups.
2. Compare the query plan before and after the index.
3. Ask a question and read the guarded SQL.

## Architecture

- `EXPLAIN QUERY PLAN` captured before and after the index and exposed over the API.
- NL→SQL accepts only a single read-only `SELECT`, run on a `query_only` connection.
- End-of-quarter surge load test.
- **Python 3.11 + FastAPI** on SQLite (stdlib).

## Run locally

```bash
cd projects/txn-ledger
./run.sh setup
./run.sh demo        # offline, no keys
./run.sh serve       # http://127.0.0.1:8016
./run.sh test
```

## Tests

pytest suite in `tests/`; run on CI by [projects-ci](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml).

## More

Full reference (architecture, design decisions, API, evals, deploy, env): [docs/DETAILS.md](docs/DETAILS.md).

Part of the [ai-portfolio](https://github.com/MarcBittner/ai-portfolio).
