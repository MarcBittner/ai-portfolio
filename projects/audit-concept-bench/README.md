# Audit Concept Bench

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://audit-concept-bench.demo.tanglement.ai)
[![license: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](LICENSE)

A health plan pays some medical claims that were billed wrong. An audit concept is a rule that
finds one kind of such error. This page tests a concept on claims that carry a chart review
answer, shows what it gets right and wrong, and writes a test spec for the engineers who build it.

**Live demo: [audit-concept-bench.demo.tanglement.ai](https://audit-concept-bench.demo.tanglement.ai)**

All claims, members, providers, payers, record notes and review answers are made up. The scores
say nothing about real claims, and nothing here is a clinical or payment decision.

![The first concept, its scores on two periods and the flagged lines](docs/main.webp)

## Try it

1. Press **Guided tour**, or pick a concept.
2. Change a setting or apply a plan term and watch both periods.
3. Press a flag, read the record notes and agree or reject.
4. Press **Write the spec**.
5. Press **Find new ideas** for code pairs without a concept and providers far above their peers.

## Concepts

| Concept | Area |
|---|---|
| Lab component billed beside the full panel | Lab coding |
| Same service paid twice | Claim edits |
| Therapy units above what a session supports | Outpatient therapy |
| Office visit inside the surgery follow-up period | Professional coding |
| Sepsis DRG not supported by the record | Inpatient DRG |

The rules are simplified for illustration and are not a coding or coverage reference.

## Stack

Python 3.11, FastAPI, one HTML page with plain JavaScript, pytest, ruff, Docker. No model runs in
it and there is no database: the claims are generated in memory from a fixed seed. A visitor's
agree and reject calls stay in the browser.

## Run it

```bash
cd projects/audit-concept-bench
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest
uvicorn bench.api:app   # http://localhost:8000
```

## Limits

No real claim formats, no diagnosis code logic, no sign-in, and settings cannot add a new
condition to a rule. The review answers were written by the same generator as the claims.
