# Audit evidence drift monitor

Compliance evidence goes stale between audits. This demo collects a weekly snapshot of a cloud account's settings, tests it against a library of controls (SOC 2, ISO 27001, FedRAMP and privacy references), and shows what drifted since last week, why, and what is about to expire. Auditor requests are answered from the collected evidence, with the failures included.

Live demo: https://audit-evidence-drift-monitor.demo.tanglement.ai

Everything is synthetic: the account, the changes, the evidence and the results. The control mapping is a short paraphrase made for the demo, not an official crosswalk, and nothing here is a certification.

## Try it (about 3 minutes)

1. On **Weekly drift** pick **Nov 23**. Four failing resources across two controls sit under one cause: a storage module rollout. Press **Draft owner note with model**: code writes the sentence about what failed and why, the model words the next step, and code rejects a step that adds a figure, an id or an action that would weaken the control.
2. Pick **Dec 7**, the latest week. The change list shows what regressed since Nov 30. The user access review still passes but fails in 9 days; that is the drift to fix before the audit, not during it.
3. Open **Auditor request** and choose **Show evidence that customer data in S3 is encrypted at rest**: the answer lists the evidence files, the controls and the frameworks they map to, and states the bucket that still fails. Choose **Is the company FedRAMP authorized?** (the demo declines to claim an authorization) and **Provide your latest penetration test report** (it reports an evidence gap and routes it to a person).
4. Open **Program health** for the four-week trend, open findings, mean days open and coverage per framework, including the controls that depend on manual uploads. Open **Check the checks** to see each control proven on a compliant, a non-compliant and a missing-field resource, and the labelled request set scored per class.

## Why it is built this way

- Findings that share one change are grouped into one cause, so the owner gets one note and one fix instead of four tickets.
- Aging records (access reviews, keys, open requests) are flagged 14 days before they fail, which is when a fix is still cheap.
- The model never decides a result. Code runs the checks, groups the causes and retrieves the evidence. The model only words a note or an answer, and code rejects a draft that cites an unknown control, invents a number, drops a failure or an expiry, or says "all" or "every" when something fails. For owner notes the facts sentence is written by code and the model only words the next step. The page shows which model tier answered; when none did, the plain text from the evidence stands.
- Authorization and certification questions are never answered from test evidence.

## Technical details

- Python 3.11, FastAPI, one static page. No database: snapshots are generated in code, the container is stateless.
- `library.py`: 14 declarative controls (collector, field, operator, limit, owner, framework references, retrieval keywords) and four weekly snapshots, with linked changes on the resources they affected. `engine.py`: resource tests (a missing field fails), per-control status (passing, expiring, failing), week-to-week drift, cause clusters, first-failure age, trend, coverage, request retrieval and the labelled evaluation.
- `draft.py`: prompts and verifiers. `gateway.py`: one call to the shared LLM gateway (`LLM_GATEWAY_URL`) returning the tier, model and latency that answered; model calls run as background jobs.
- API: `GET /api/week/{n}`, `GET /api/trend`, `POST /api/week/{n}/note/{cause}`, `POST /api/week/{n}/ask`, `GET /api/job/{id}`, `GET /api/check`, `GET /health`.
- Tests: `pytest -q`. Lint: `ruff check src tests`. Deploy: Dockerfile listens on `$PORT`, `/health` returns 200, 256 MB (`oracle.conf`).
