# care-referral-event-pipeline

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](LICENSE)
[![Python 3.11+](https://img.shields.io/badge/python-3.11%2B-blue)](https://www.python.org/)
[![Ruff](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/astral-sh/ruff/main/assets/badge/v2.json)](https://github.com/astral-sh/ruff)

![care-referral-event-pipeline](docs/screenshot.png)

A care referral arrives from a clinic or a partner, identifiers are removed, benefit rules decide which programs the patient qualifies for, and tasks land in the right care team's queue. Every step is an event you can read and replay, so a coordinator can answer "why was this patient routed here?" without guessing.

**Live:** https://care-referral-event-pipeline-demo.tanglement.ai. Synthetic data only.

## Try this

1. Open the live demo and press **Submit referral**. The note holds a phone number, an SSN, a member number and a birth date; the log shows what was found by kind, never the value.
2. Read the four programs the patient was routed to, and the rule that fired for each in the log.
3. Press **Send it again (same key)**. The duplicate returns the same referral and writes no new events.
4. Tick **Simulate a downstream timeout** and submit. The stage retries and the referral still routes.
5. Press **Replay the log and compare**. The state rebuilt from events alone matches the live state.

## Architecture

- Intake redacts free text before the first event is written, so raw identifiers never reach the log or any later stage (or a model).
- Each stage consumes one event type and appends the next: received, redacted, eligibility evaluated, then routed or sent to human review.
- Intake is idempotent on a client key; a failing stage retries twice, then the referral is dead-lettered for a person.
- Eligibility rules return the rule that fired, so decisions are explainable.
- The five design decisions with their trade-offs are shown in the page and at `/api/architecture`.

## Technical details

Python 3.11, FastAPI, pydantic. The log, projection and queue are in memory for the demo (`pipeline.py`); in production the log would sit on a durable stream and database with one consumer per stage. Checks: Luhn on member numbers, area and group rules on SSNs. Endpoints: `POST /api/referrals` (header `Idempotency-Key`), `GET /api/referrals/{id}`, `/api/events`, `/api/metrics`, `/api/replay`, `/api/dead-letters`, `/api/architecture`, `/health`.

```sh
pip install -e ".[dev]" && pytest -q
uvicorn care_referral_pipeline.api:app --port 8080
```
