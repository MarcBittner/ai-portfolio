# pii-redactor

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](LICENSE)
[![Python 3.11+](https://img.shields.io/badge/python-3.11%2B-blue)](https://www.python.org/)
[![Ruff](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/astral-sh/ruff/main/assets/badge/v2.json)](https://github.com/astral-sh/ruff)

![pii-redactor](docs/screenshot.png)

Detect and redact PII in text with a deterministic regex and checksum core, plus an optional LLM entity pass for names, organizations and locations.

**Live:** https://pii-redactor-zuge.onrender.com (free instance; the first load can take ~30–50 s to wake). Synthetic sample data; also runs on your own data.

## Try this

1. Open the live demo and paste some text.
2. Pick a redaction style and read the spans.
3. Toggle the LLM pass to add names and locations.

## Architecture

- Structured types by regex; cards, IBANs and IPs confirmed by checksum or range.
- Five redaction styles with stable per-value replacement.
- LLM entity pass merges with regex spans and degrades to regex-only.
- **Python 3.11 + FastAPI**; measured precision/recall benchmark.

## Run locally

```bash
cd projects/pii-redactor
./run.sh setup
./run.sh demo        # offline, no keys
./run.sh serve       # http://127.0.0.1:8001
./run.sh test
```

## Tests

pytest suite in `tests/`; run on CI by [projects-ci](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml).

## More

Full reference (architecture, design decisions, API, evals, deploy, env): [docs/DETAILS.md](docs/DETAILS.md).

Part of the [ai-portfolio](https://github.com/MarcBittner/ai-portfolio).
