# attack-surface

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](LICENSE)
[![Python 3.11+](https://img.shields.io/badge/python-3.11+-blue.svg)](https://www.python.org)
[![Ruff](https://img.shields.io/badge/lint-ruff-261230.svg)](https://github.com/astral-sh/ruff)

![attack-surface](docs/screenshot.png)

Attack-surface enumeration that maps each finding to the SOC 2 / ISO 27001 control it affects, with an LLM-written board-ready narrative and a before/after remediation diff.

**Live:** https://attack-surface-6pma.onrender.com (free instance; the first load can take ~30–50 s to wake). Synthetic sample data; also runs on your own data.

## Try this

1. Open the live demo and run the sample scan.
2. Read findings, severities and the controls they fail.
3. Apply the remediation diff and watch posture and controls flip.

## Architecture

- Subdomains from Certificate Transparency (fixture mode offline, passive live mode opt-in).
- Deterministic findings and control mapping; the model only writes the narrative.
- Routing chain with a deterministic template fallback, so it runs with zero keys.
- **Python 3.11 + FastAPI**, static UI.

## Run locally

```bash
cd projects/attack-surface
./run.sh setup
./run.sh demo        # offline, no keys
./run.sh serve       # http://127.0.0.1:8015
./run.sh test
```

## Tests

pytest suite in `tests/`; run on CI by [projects-ci](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml).

## More

Full reference (architecture, design decisions, API, evals, deploy, env): [docs/DETAILS.md](docs/DETAILS.md).

Part of the [ai-portfolio](https://github.com/MarcBittner/ai-portfolio).
