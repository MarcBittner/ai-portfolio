# postureline

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](LICENSE)
[![Python 3.11+](https://img.shields.io/badge/python-3.11+-blue.svg)](https://www.python.org)
[![Ruff](https://img.shields.io/badge/lint-ruff-261230.svg)](https://github.com/astral-sh/ruff)

![postureline](docs/screenshot.png)

One security-posture and compliance engine over two surfaces (a data warehouse and an internet-exposure inventory): scan → findings → six-framework control crosswalk → severity posture → LLM narrative → remediation diff.

**Live:** https://postureline-aq10.onrender.com (free instance; the first load can take ~30–50 s to wake). Synthetic sample data; also runs on your own data.

## Try this

1. Open the live demo and scan the **warehouse** surface: unmasked sensitive columns appear as findings with a control crosswalk.
2. Switch to the **exposure** surface and compare its posture against the warehouse's.
3. Apply the remediation diff and watch the posture score change.

## Architecture

- Both surfaces reduce to one canonical `Finding`; the core is surface-agnostic.
- Crosswalk to SOC 2, HIPAA, ISO 27001, NIST 800-53, NIST 800-171 and CMMC.
- Warehouse: DuckDB with Snowflake-compatible SQL, masking-policy-as-code (DDL + Terraform), k-anonymity.
- Exposure: structural detectors over hosts, services, TLS certs (reserved documentation IP ranges).
- **LLM narrates, code decides** severity; chain falls back to a deterministic generator.
- FastAPI + static console; runs offline with no secrets.

## Run locally

```bash
cd projects/postureline
./run.sh setup
./run.sh serve   # http://127.0.0.1:8025
./run.sh test
```

## Tests

77 test functions (`tests/`); run on CI by [projects-ci](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml).

## More

Full reference (API, data model, routing, evals, deploy, env): [docs/DETAILS.md](docs/DETAILS.md). Specs: [docs/spec](docs/spec/).

Part of the [ai-portfolio](https://github.com/MarcBittner/ai-portfolio).
