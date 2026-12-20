# design-diff-incident-desk

[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![Python 3.11+](https://img.shields.io/badge/python-3.11%2B-blue)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

One change on a small payments-style service, followed through the three jobs of a hands-on lead engineer: judge the **design** before it is built, review the **code** that implements it, and **debug the production incident** when it fails. At each step it writes down what a lead would write: the findings, the question for the author, the decision, the root cause and the follow-up actions.

**Live:** https://design-diff-incident-desk-demo.tanglement.ai (all samples are fictional).

## Try this (about 3 minutes)

1. **Design review.** Press *Quote service: fast to ship, retries unsafely*. Verdict HOLD: retried writes have no idempotency key, outbound calls wait 30 s, retries are immediate. Each finding shows the design fact it read and the question for the author. Press *Refund service* to see a sound design ship with one condition.
2. **Code review.** Press *Charge retry loop*. Three comments, each with a line number: a retry loop with no idempotency key (a retried charge posts twice), an outbound call with no timeout, no test in the diff. Press *Idempotent charge, with test* and it gets no comments.
3. **Incident.** Press *Checkout latency spike*. It finds the first warning, the deploy just before it, and a retry storm as the cause, with three actions. Press *Ledger writes stall* for a different cause (connection pool exhausted by one slow query). Paste your own log in the same format.

The three steps connect: the design hold in step 1 is the bug in step 2's diff and the outage in step 3.

## Why it is built this way

- **The rules are code you can read.** Ten design checks, six diff rules and three incident patterns, each a few lines. No model decides anything, so the result is the same every time and a reviewer can argue with a rule instead of a mood.
- **Every finding is actionable.** A finding names the line or fact it read and says what to change or ask.
- **One bar, stated once.** A critical finding, or three high ones, holds a design; a lead trades speed against everything else except those.
- **Honest limits.** Rules catch known shapes of failure. An unknown log pattern says "no known pattern" instead of guessing.

## Run locally

```bash
cd projects/design-diff-incident-desk
./run.sh setup && ./run.sh serve   # http://127.0.0.1:8055
./run.sh test
```

## Technical details

- Python 3.11, FastAPI, pydantic; one static page, no build step, no database, no external calls. Container: `Dockerfile`, non-root, serves on `$PORT`, `GET /health`, 128 MB.
- `design.py`: ten checks over design facts (idempotency, timeouts, retry schedule, dead-letter queue, index coverage, stateless scaling, service level target, observability, backward-compatible migration, rehearsed rollback); weighted score; verdict; decision text.
- `codereview.py`: line rules over a unified diff (retry without key, call without timeout, swallowed exception, query in a loop, credential in source, no test).
- `incident.py`: parses `HH:MM:SS LEVEL source message`, finds the first warning and the last deploy before it, matches cause patterns.
- API: `GET /api/samples`, `POST /api/design`, `POST /api/diff`, `POST /api/incident`.
- Tests: `tests/` (each design check fires on its own mutation, verdict thresholds, rule hits with line numbers, incident causes, API round trip). CI: `projects-ci`.
