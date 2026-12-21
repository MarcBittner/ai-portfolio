# Technical standards and code-review checklist

The rules a change to this service is reviewed against. The Standards screen in the app shows the machine-checkable
part of this list from the running build.

## Architecture rules

1. Business rules live in `src/legalplan/rules.py` and the plan tables. Views translate HTTP; they do not re-implement
   eligibility arithmetic, waiting periods or fee splits.
2. External systems are reached only through the connector microservice over HTTP (`connectors.call`). No imports of
   connector code into the Django app.
3. Every outbound integration attempt writes one `IntegrationEvent` row with the shared request id, attempt number,
   status code, latency and outcome. A retry is visible, never silent.
4. Anything that changes a member or matter writes an `AuditEvent` row.
5. Inbound webhooks verify the HMAC-SHA256 signature before parsing the body, and treat `X-Event-Id` as an
   idempotency key with a unique constraint in PostgreSQL.
6. Money is computed with `Decimal` and rounded half-up; stored amounts are decimal strings in the API response.

## Python and Django standards

- Python 3.11+, type hints on module boundaries, no mutable default arguments.
- Django 5 with Django REST Framework; API paths are versioned under `/api/v1/`.
- Migrations are committed with the model change; `GET /api/v1/standards` reports pending migrations and must show 0.
- Settings come from environment variables with safe local defaults; no secrets in the repository.
- Tests: `pytest` with `pytest-django`. A bug fix adds a test that fails before the fix. Tests run on SQLite locally
  and on PostgreSQL in CI (`ci-services`) and in the container.
- Lint: `ruff check src tests services` must pass with the project configuration in `pyproject.toml`.

## Front-end standards

- React 18 function components and hooks, strict TypeScript (`tsc --noEmit` must pass).
- Material UI for components; layout comes from the SASS sheet `web/src/styles.scss` (variables, nesting, breakpoints).
- Every control has a visible label or `aria-label`; radio groups are used for member and matter selection so keyboard
  and screen-reader users get the same flow.
- Every API error is shown to the user as a sentence (MUI Alert); no silent failures.
- `npm run typecheck && npm run test && npm run build` must pass.

## Delivery standards

- One container image: multi-stage build, non-root user (uid 1001), reads `$PORT`, exposes `GET /health`, small memory
  footprint, write paths limited to the data directory and `/tmp`.
- The README carries plain-language steps and a Technical details section; no company names, posting text or real
  member data in the repository.
- Code review checklist for every pull request:
  1. Does the change keep rules out of views and screens?
  2. Does every new external call go through `connectors.call` with a trace row and a bounded retry count?
  3. Is a new failure path visible in the UI (failed step, reason, retry)?
  4. Are numbers and wording truthful to what the service actually did (database engine, model tier, test count)?
  5. Are tests and lint green under Python 3.11, and the web checks green on Node 20/22?
  6. Does anything leak a secret, a real person or a host name into the public repository?

## Decisions

Architecture decisions are recorded in `docs/adr/`. Start with `docs/adr/0001-two-services-one-container.md`.
