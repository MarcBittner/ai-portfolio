# doc-extract

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](LICENSE)
[![Python 3.11+](https://img.shields.io/badge/python-3.11%2B-blue)](https://www.python.org/)
[![Ruff](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/astral-sh/ruff/main/assets/badge/v2.json)](https://github.com/astral-sh/ruff)

![doc-extract](docs/screenshot.png)

Schema-driven structured extraction: typed fields from documents with per-field confidence, validation and provenance spans. The deterministic regex core needs no model or network.

**Live:** https://doc-extract-804a.onrender.com (free instance; the first load can take ~30–50 s to wake). Synthetic sample data; also runs on your own data.

## Try this

1. Open the live demo and choose the invoice sample.
2. Read each field with its confidence and source span.
3. Add a field alias to the schema and re-extract.

## Architecture

- Schemas are data: a new document type is a dict entry.
- Label-anchored capture first, global-pattern fallback second.
- Optional LLM pass fills only the fields the core left empty.
- **Python 3.11 + FastAPI**, static UI.

## Run locally

```bash
cd projects/doc-extract
./run.sh setup
./run.sh demo        # offline, no keys
./run.sh serve       # http://127.0.0.1:8003
./run.sh test
```

## Tests

pytest suite in `tests/`; run on CI by [projects-ci](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml).

## More

Full reference (architecture, design decisions, API, evals, deploy, env): [docs/DETAILS.md](docs/DETAILS.md).

Part of the [ai-portfolio](https://github.com/MarcBittner/ai-portfolio).
