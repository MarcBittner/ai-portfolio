# promptguard

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](LICENSE)
[![Python 3.11+](https://img.shields.io/badge/python-3.11%2B-blue)](https://www.python.org/)
[![Ruff](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/astral-sh/ruff/main/assets/badge/v2.json)](https://github.com/astral-sh/ruff)

![promptguard](docs/screenshot.png)

A deterministic LLM firewall: scans prompts for injection, jailbreak and exfiltration and responses for secret and PII leakage, returning a verdict, risk score and findings.

**Live:** https://promptguard-26l9.onrender.com (free instance; the first load can take ~30–50 s to wake). Synthetic sample data; also runs on your own data.

## Try this

1. Open the live demo and scan a benign prompt.
2. Scan an injection attempt and read the block verdict.
3. Scan a response containing a secret-shaped token.

## Architecture

- About 18 direction-aware regex rules, no model or network.
- Verdict is allow, flag or block with a 0 to 1 risk score.
- Findings carry category and length, never the value.
- Optional LLM classifier; **Python 3.11 + FastAPI**; measured benchmark.

## Run locally

```bash
cd projects/promptguard
./run.sh setup
./run.sh demo        # offline, no keys
./run.sh serve       # http://127.0.0.1:8005
./run.sh test
```

## Tests

pytest suite in `tests/`; run on CI by [projects-ci](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml).

## More

Full reference (architecture, design decisions, API, evals, deploy, env): [docs/DETAILS.md](docs/DETAILS.md).

Part of the [ai-portfolio](https://github.com/MarcBittner/ai-portfolio).
