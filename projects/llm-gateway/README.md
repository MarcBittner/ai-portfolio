# llm-gateway

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](LICENSE)
[![Python 3.11+](https://img.shields.io/badge/python-3.11+-blue.svg)](https://www.python.org)
[![Ruff](https://img.shields.io/badge/lint-ruff-261230.svg)](https://github.com/astral-sh/ruff)

![llm-gateway](docs/screenshot.png)

A provider-agnostic LLM gateway that puts governance on the request path: input firewall, redaction, routing, output firewall and a tamper-evident audit log.

**Live:** https://llm-gateway-s19b.onrender.com (free instance; the first load can take ~30–50 s to wake). Synthetic sample data; also runs on your own data.

## Try this

1. Open the live demo and send a clean prompt.
2. Send an injection or a secret and read the block or redaction.
3. Verify the audit chain.

## Architecture

- `gateway.complete` is the single orchestrator over pure stages.
- Routing: paid, local, free, then a deterministic offline mock.
- Audit stores only redacted text; findings never echo a secret.
- **Python 3.11 + FastAPI** with a web console.

## Run locally

```bash
cd projects/llm-gateway
./run.sh setup
./run.sh demo        # offline, no keys
./run.sh serve       # http://127.0.0.1:8010
./run.sh test
```

## Tests

pytest suite in `tests/`; run on CI by [projects-ci](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml).

## More

Full reference (architecture, design decisions, API, evals, deploy, env): [docs/DETAILS.md](docs/DETAILS.md).

Part of the [ai-portfolio](https://github.com/MarcBittner/ai-portfolio).
