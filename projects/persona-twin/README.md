# persona-twin

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](LICENSE)
[![Python 3.11+](https://img.shields.io/badge/python-3.11%2B-blue)](https://www.python.org/)
[![Ruff](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/astral-sh/ruff/main/assets/badge/v2.json)](https://github.com/astral-sh/ruff)

![persona-twin](docs/screenshot.png)

Query AI digital twins of synthetic personas: each answers in character, grounded in its own retrieved documents, with citations validated against what was retrieved.

**Live:** https://persona-twin-dm2g.onrender.com (free instance; the first load can take ~30–50 s to wake). Synthetic sample data; also runs on your own data.

## Try this

1. Open the live demo and pick a persona.
2. Ask a question and read the cited sources.
3. Ask something out of scope and watch it refuse.

Answers use the shared free-LLM gateway when `LLM_GATEWAY_URL` is set (the hosted demo does). The model line under each answer names the tier that answered, for example `fallback: qwen2.5-3b-instruct (small CPU model)`. When the gateway is busy or out of quota the demo falls back to its offline extractive mode, and says so there too.

## Architecture

- RAG as swappable stages: chunking, embedding, hybrid retrieval, reranking, grounded generation.
- Ports with offline defaults: hash embedder, in-memory store, mock LLM.
- Provider routing with fallback and a circuit breaker.
- Layered evaluation; **Python 3.11 + FastAPI**.

## Run locally

```bash
cd projects/persona-twin
./run.sh setup
./run.sh demo        # offline, no keys
./run.sh serve       # http://127.0.0.1:8000
./run.sh test
```

## Tests

pytest suite in `tests/`; run on CI by [projects-ci](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml).

## More

Full reference (architecture, design decisions, API, evals, deploy, env): [docs/DETAILS.md](docs/DETAILS.md).

Part of the [ai-portfolio](https://github.com/MarcBittner/ai-portfolio).
