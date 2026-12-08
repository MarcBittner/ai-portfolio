# rtc-guard

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](LICENSE)
[![Python 3.11+](https://img.shields.io/badge/python-3.11+-blue.svg)](https://www.python.org)
[![Ruff](https://img.shields.io/badge/lint-ruff-261230.svg)](https://github.com/astral-sh/ruff)

![rtc-guard](docs/screenshot.png)

Scoped real-time (WebRTC) access tokens, an adversarial suite that tries to break them, and an AV-pipeline threat model.

**Live:** https://rtc-guard-cb5n.onrender.com (free instance; the first load can take ~30–50 s to wake). Synthetic sample data; also runs on your own data.

## Try this

1. Open the live demo and mint a scoped token.
2. Run the adversarial suite and read the results.
3. Audit a hand-built grant for over-permissioning.

## Architecture

- Builder mints least-privilege signed grants; breaker forges, replays, escalates and downgrades them.
- Least-privilege grant auditor explains a proposed grant in plain English.
- Threat model served at `/threat-model`.
- **Python 3.11 + FastAPI**, offline deterministic core.

## Run locally

```bash
cd projects/rtc-guard
./run.sh setup
./run.sh demo        # offline, no keys
./run.sh serve       # http://127.0.0.1:8013
./run.sh test
```

## Tests

pytest suite in `tests/`; run on CI by [projects-ci](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml).

## More

Full reference (architecture, design decisions, API, evals, deploy, env): [docs/DETAILS.md](docs/DETAILS.md).

Part of the [ai-portfolio](https://github.com/MarcBittner/ai-portfolio).
