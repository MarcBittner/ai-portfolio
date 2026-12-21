# Player account integration hub

[![projects-ci](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live demo: https://player-account-integration-hub.demo.tanglement.ai

A signup for a regulated betting account is never one call. It goes through identity verification, fraud and AML screening, a geolocation check, the self-exclusion registry and finally a welcome message, each owned by a different team and some by outside vendors. When one of them says no, or is slow, or changes its contract, the people who asked for the feature want to know why and what it will cost.

This demo does two things with five stand-in services:

1. **Run a signup.** Pick a sample player. You see each service's answer, the team that owns it, the contract version it enforced and its time against its own budget. A player who is under age, outside a licensed state or self-excluded stops at the service that owns that rule and gets no message. A missing field is reported as a contract error for manual review, not silently treated as a denial.
2. **Check a stakeholder request.** Marketing wants SMS at signup, Product wants SSN optional, Legal wants a new state, Risk wants a second AML vendor. Each request shows which services and outside partners it touches, what it adds to the end-to-end time, whether it breaks a contract, and which owners to talk to before building. The answer is ship, needs review or blocked.

## Run it

```
pip install -e .[dev]
uvicorn pah.api:app --port 8080
pytest -q
```

## Technical details

- Python 3.11, FastAPI, pydantic. No database and no model calls: every answer is deterministic so a run can be repeated and tested.
- `core.py` holds the service table (owner, contract version, latency budget, required fields), the per-service decision rules and the change catalogue. Per-call times are derived from a hash of the player reference so the same player always gets the same trace.
- A call whose payload lacks a field its contract requires returns `contract_error` before any rule runs.
- All data are made-up samples. Age is computed against a fixed date so tests do not drift.
- Endpoints: `GET /health`, `GET /api/services`, `GET /api/samples`, `POST /api/signup`, `GET /api/changes`, `GET /api/changes/{key}`.
