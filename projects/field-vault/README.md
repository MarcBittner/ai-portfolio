# field-vault

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](LICENSE)
[![Python 3.11+](https://img.shields.io/badge/python-3.11+-blue.svg)](https://www.python.org)
[![Ruff](https://img.shields.io/badge/lint-ruff-261230.svg)](https://github.com/astral-sh/ruff)

![field-vault](docs/screenshot.png)

Field-level de-identification, least-privilege access and a tamper-evident audit trail for regulated records, with a measured re-identification risk view.

**Live:** https://field-vault-ae0k.onrender.com (free instance; the first load can take ~30–50 s to wake). Synthetic sample data; also runs on your own data.

## Try this

1. Open the live demo and read the de-identified claims.
2. Try a field read under different roles and purposes.
3. Open the audit log and run the tamper check.

## Architecture

- Records are de-identified on arrival; recovery is a separate, stricter action.
- LLM finds PHI spans in free text, deterministic code redacts them.
- k-anonymity view shows linkage risk on quasi-identifiers.
- Hash-chained audit that never stores a field value. **Python 3.11 + FastAPI**.

## Run locally

```bash
cd projects/field-vault
./run.sh setup
./run.sh demo        # offline, no keys
./run.sh serve       # http://127.0.0.1:8012
./run.sh test
```

## Tests

pytest suite in `tests/`; run on CI by [projects-ci](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml).

## More

Full reference (architecture, design decisions, API, evals, deploy, env): [docs/DETAILS.md](docs/DETAILS.md).

Part of the [ai-portfolio](https://github.com/MarcBittner/ai-portfolio).
