# legal-plan-enrollment-portal

[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](LICENSE)
[![Python 3.11+](https://img.shields.io/badge/python-3.11%2B-blue)](https://www.python.org/)
[![Django 5](https://img.shields.io/badge/Django-5-092E20?logo=django&logoColor=white)](https://www.djangoproject.com/)
[![PostgreSQL](https://img.shields.io/badge/PostgreSQL-15-336791?logo=postgresql&logoColor=white)](https://www.postgresql.org/)
[![React 18](https://img.shields.io/badge/React-18-61DAFB?logo=react&logoColor=black)](https://react.dev/)

A group legal plan open-enrollment and member portal: employers open an enrollment window, members elect a plan and payroll takes the premium, then the same members use the plan for matter intake. It is a React 18, Material UI 6 and SASS front end over a Django REST Framework API on PostgreSQL, with a separate integration microservice that talks to the external systems a legal plan depends on. Everything is synthetic: five invented members, three employer groups, three plans and the network attorneys and fee table of a made-up legal plan.

**Live:** https://legal-plan-enrollment-portal-demo.tanglement.dev

## What it shows

- **Open enrollment with a rules check and a payroll step.** Each employer has its own enrollment window. Taking a plan election checks the window and the member in PostgreSQL, asks the payroll microservice to set the monthly premium deduction (retrying a transient failure), and only then changes the member's plan in one transaction. A closed window, a terminated member, an unchanged plan or a payroll outage refuses in plain sentences and leaves the plan as it was.
- **The full stack a legal plan web application is built on.** React and Material UI screens with a SASS layout sheet, a Django 5 + DRF API under versioned `/api/v1/` routes, and PostgreSQL 15 doing the real work (relations, unique constraints, migrations). The running `/health` and the Standards screen both name the database engine and version they are actually talking to.
- **Integrations as a microservice.** The Django API calls a separate connector service over HTTP (`:8090`) for the five external systems: employer HR feed, attorney network, document vault, billing ledger and notification gateway. Every attempt is written to the integration event log with request id, attempt number, status code and latency.
- **Retries and a failure you can watch.** Opening a matter with the provider directory set to *one transient failure* shows a 503, an automatic retry and then the attorney slot, document packet, billing split and member notice. Setting it to *outage* exhausts three retries, leaves the matter in `integration_failed` naming the step that failed, and *Retry from the failed step* finishes the work without repeating the steps that already succeeded.
- **An inbound webhook with a signature and an idempotency key.** The employer HR feed posts a signed coverage update (HMAC-SHA256 in `X-Signature`, unique `X-Event-Id`). Sending the same event twice updates the member once and answers `duplicate` the second time; a bad signature is rejected and never recorded as a processed event.
- **Rules first, then model wording.** The coverage assistant computes its answer from the plan rules in PostgreSQL and asks the shared LLM gateway for one short plain-language sentence. The gateway tier is labelled in the UI, and any percentage, dollar amount or day count the model adds that is not in the plan facts is flagged and the rules answer is shown instead.
- **Technical standards as a live check.** The Standards screen reads the image build (ruff, pytest count) and the running process (Django version, applied and pending migrations, database engine, versioned route count, container user) — the same checklist a reviewer works from in `docs/STANDARDS.md`.

## Try this (about three minutes)

0. **Enrollment.** Priya Raman (Riverside Health, window open) elects the Gold plan: the result names the payroll entry, the premium and the effective date. Pick *One transient failure* first to see payroll answer 503 and succeed on the second attempt (Integrations tab), or *Payroll outage* to see the election refused with the plan unchanged. Lena Brooks (Harbor & Pine, window closed) is refused with the closing date.
1. **Members & eligibility.** Dana (M-1001, Gold plan) is eligible for will and estate planning at 100%. Switch to Priya (M-1003, Silver plan, enrolled 15 days ago) and verify again: the API asks the employer HR feed, then refuses on the 30-day waiting period and says how many days she has been enrolled.
2. **Matter intake.** Keep the default provider condition (*One transient failure, then up*) and press *Submit matter*. The trace shows `provider-network` attempt 1 returning 503 and attempt 2 returning the attorney and slot, followed by the document packet, the fee split and the notice. Then choose *Outage* for another member, submit, and press *Retry from the failed step* after the failure card appears.
3. **Integrations.** Press *Send employer-feed webhook* twice. The first call updates Priya's coverage start to 2025-11-01; the second answers `duplicate` for the same event id. Back on Members & eligibility, Priya is now eligible for will and estate planning.
4. **Coverage assistant.** Ask Priya's question. The rules answer is deterministic; the model wording (if the gateway answers) is labelled with its tier and checked against the plan facts.
5. **Standards.** Read the release checks, then press *Restore sample data* in the header to put the sample members and the sample matter back.

## Why built this way

- **Rules in one place.** Coverage, waiting periods and eligibility live in `src/legalplan/rules.py` and the plan tables; the API only translates results to JSON and the React screens only render them. A refusal is a list of plain sentences, the same shape everywhere.
- **The external systems are a service, not imports.** The connector has its own process, port and HTTP contract, so the same code path is exercised in tests (a real server on a random port) and in the container. Retries and the trace live in the Django client (`connectors.py`), where a reviewer can find them.
- **PostgreSQL is real, including in the tests when a server is provided.** The live container starts its own PostgreSQL cluster on a unix socket and sets `DATABASE_URL`; without `DATABASE_URL` (plain local pytest) the settings fall back to SQLite so the suite still runs in one command. CI provides `postgres` through `ci-services`, so the suite runs on PostgreSQL there.
- **Honest model labels.** The assistant shows the gateway's `x_tier` and `x_label` when a model answered, says so when the gateway is unavailable, and always keeps the deterministic rules answer on screen. A guard rejects any number in the model wording that does not appear in the plan facts.
- **One container, two processes.** The image runs PostgreSQL, the connector microservice and gunicorn (one worker, two threads) as a non-root user. `docs/adr/0001-two-services-one-container.md` explains the trade-off; the Django API still talks to the connector over HTTP.

## Technical details

**Stack**

- Front end: React 18, Material UI 6, SASS (`web/src/styles.scss`), TypeScript, Vite 5, Vitest + Testing Library.
- Backend: Python 3.11, Django 5.2, Django REST Framework 3.15, Gunicorn, psycopg 3.
- Data: PostgreSQL 15 (live container and CI via `ci-services`); SQLite fallback for local tests without `DATABASE_URL`.
- Integrations: `services/connector/app.py`, a stdlib HTTP service on `:8090` with synthetic adapters for `employer-hr-feed`, `provider-network`, `document-vault`, `billing-ledger`, `notification-gateway` and `payroll`.
- Opened matter fees are split by the connector with `Decimal`: gross = fee table by matter type; plan pays = gross x coverage% rounded half-up; member pays the difference.

**Layout**

```
src/legalplan/        settings, models, rules, service (use cases), connectors (retry client),
                      llm (gateway client), views, urls, seed, management command seed_demo
services/connector/   external-system adapter microservice
tests/                pytest: rules, connector, API, enrollment, webhook, assistant guard, standards
web/                  React + Material UI + SASS app, Vitest tests
deploy/start.sh       initialises PostgreSQL, migrates, seeds, starts connector and gunicorn
deploy/build_info.py  turns the build-time pytest report into build-info.json
docs/STANDARDS.md     code-review checklist and technical standards
docs/adr/             architecture decision record
```

**API (`/api/v1/`)**

| Method | Path | Purpose |
|---|---|---|
| GET | `/health` | liveness plus the database engine and version |
| GET | `/api/v1/meta` | members with plan rules, matter types, connector systems |
| GET | `/api/v1/members` | member list |
| POST | `/api/v1/members/<employee_id>/eligibility` | employer-feed check + plan rule evaluation |
| GET | `/api/v1/enrollment` | employer windows with state, plans with premiums, recent elections |
| POST | `/api/v1/enrollment/elect` | take a plan election: window rules, payroll deduction, plan change (`payroll_fault`: none, transient, outage) |
| GET | `/api/v1/matters` | recent matters |
| POST | `/api/v1/matters` | create a matter and run the integration chain (`provider_fault`: none, transient, outage) |
| GET | `/api/v1/matters/<code>` | one matter with its integration trace |
| POST | `/api/v1/matters/<code>/retry` | resume an `integration_failed` matter from its first missing step |
| GET | `/api/v1/integrations/events` | integration event log (filter with `?matter=<code>`) |
| POST | `/api/v1/integrations/employer-feed` | signed webhook (`X-Event-Id`, `X-Signature`) |
| POST | `/api/v1/integrations/employer-feed/simulate` | sends the sample signed delivery through the same path |
| GET | `/api/v1/integrations/webhooks` | webhook inbox |
| POST | `/api/v1/assist/coverage` | rules answer + guarded model wording |
| GET | `/api/v1/standards` | release checks from build and runtime |
| GET | `/api/v1/audit` | audit trail |
| POST | `/api/v1/demo/reset` | restore the sample data |

**Data model** (`src/legalplan/models.py`): `EmployerGroup`, `Plan` (monthly premium), `EnrollmentWindow` (one per employer), `Election`, `PlanCoverage` (unique per plan and matter type), `Member`, `Matter`, `IntegrationEvent`, `WebhookEvent` (unique `event_id`), `AuditEvent`.

**Environment**

| Variable | Meaning |
|---|---|
| `DATABASE_URL` | PostgreSQL URL; unset means SQLite at `/tmp/legalplan.sqlite3` (or `LEGALPLAN_SQLITE`) |
| `CONNECTOR_URL` | connector microservice base URL (default `http://127.0.0.1:8090`) |
| `LLM_GATEWAY_URL` | shared gateway base URL; unset means the assistant uses the rules answer only |
| `LEGALPLAN_WEBHOOK_SECRET` | HMAC secret for the employer-feed webhook (demo default in settings) |
| `WEB_DIST` | built React assets directory (image: `/app/web/dist`) |
| `BUILD_INFO_FILE` | path to `build-info.json` written at image build |
| `PORT` | listen port (8080) |

**Run locally**

```sh
python -m venv .venv && . .venv/bin/activate
pip install -e '.[dev]'
cd web && npm ci && npm run build && cd ..
python services/connector/app.py --port 8090 &
PYTHONPATH=src python -m django migrate --noinput
PYTHONPATH=src python -m django seed_demo
PYTHONPATH=src gunicorn legalplan.wsgi:application --bind 127.0.0.1:8080
```

Tests: `PYTHONPATH=src:services pytest -q` and from `web/`: `npm run typecheck && npm run test && npm run build`. The image build runs the same commands and records the pytest result in `build-info.json`.

Independent portfolio demo with synthetic data. Not affiliated with any insurer or legal-plan provider.
