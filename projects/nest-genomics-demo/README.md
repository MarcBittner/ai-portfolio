# nest-genomics-demo

A genetic test order and results desk where an order or a result is never lost or duplicated across the EHR, the lab and the patient, built on synthetic data with NestJS, GraphQL, PostgreSQL and React.

Independent portfolio demo built for Nest Genomics; not affiliated with Nest Genomics and not their product.

Every patient, lab, price and result in this demo is synthetic and invented. The triage criteria are illustrative and are not clinical guidance. No HIPAA compliance is claimed. No AI model is used on the guided path.

## Why this fits Nest Genomics

The role is a senior full-stack engineer on a small team working in TypeScript, React, GraphQL, NestJS and Node, with testing and continuous integration, on one platform that sits between EHRs, labs and patients. The stated problem is that an order or a result is never lost or duplicated. This demo is that problem, small enough to read in an afternoon:

- Triage worklist of 40 synthetic patients, each with the reason it was flagged, and a patient education and consent page. The Order button stays disabled until consent is recorded, and the server refuses the order mutation too.
- Smart order across three fictional labs, with the order state machine (draft, consented, submitted, accepted, resulted), an idempotency key so a resubmit returns the same order, an outbox with retry and backoff, and a dead-letter state with Retry.
- Results inbox: an HMAC-signed lab webhook (a bad signature gets 401), matched to patient and order and delivered as a FHIR R4 DiagnosticReport to a mock EHR pane. Reconciliation lists orders with no result after N days and results with no order, each with Repair.

Where the stack is concerned, be plain about it: GraphQL and NestJS are not in my production record. This build is the proof that I can work in them, not a claim of years of use. The idempotency, outbox, signed webhook and reconcile-and-repair patterns are ported from my C# order-to-ERP ledger sync project (`order-erp-ledger-sync`) to TypeScript.

Where AI is used: nowhere on this page. Flags come from a rules engine (no model); the consent gate, the order state machine, signature checks, de-duplication and reconciliation are tested code that decides. A model could draft patient-friendly education text or summarise a result for the clinician in a real build, and that is exactly where I would put a human review step; it is not part of this demo.

## Try this (about 3 minutes)

1. Triage: click a patient marked "needed", tick the education box, type a name, Record consent.
2. Order: pick a lab, Place order, then Double-submit (same key): two requests, one order.
3. "Lab API fails once", then place an order: the desk retries with backoff and the order is accepted. "Fails 3 times" dead-letters it; use Retry.
4. Results: Deliver result, Deliver twice (one result stored), Bad signature (HTTP 401).
5. Reconciliation: Repair the result with no order, and an order with no result; open the report in the mock EHR.

Each visitor gets their own seeded copy (header `x-demo-session`, one per browser tab). "Reset demo data" restores the seed.

## Technical details

- API: NestJS 10 with a schema-first GraphQL API (`@nestjs/graphql`, Apollo Server 4) and one REST route, `POST /webhooks/lab`, for the signed lab webhook. `GET /health` returns 200.
- Data: PostgreSQL via `pg`. Every table is keyed by a session id; a session is seeded on first use under an advisory lock and purged after two hours.
- Idempotency: `UNIQUE (sid, idempotency_key)` plus `INSERT ... ON CONFLICT DO NOTHING`. Three concurrent submits with one key give one order, and only the winner dispatches. Dispatch is claimed with an atomic `UPDATE ... WHERE outbox_status <> 'sending'`, so two concurrent Retry calls send once.
- Webhook: HMAC-SHA256 over the raw body (`rawBody: true`), compared with `timingSafeEqual`. Duplicate lab result ids hit `UNIQUE (sid, lab_code, external_id)` and are stored once. A result whose lab reference matches no order is stored unlinked and shown in reconciliation.
- FHIR: each delivered report is built as a DiagnosticReport and validated with ajv against the vendored HL7 FHIR R4 JSON schema (`src/fhir/fhir.schema.json`, from hl7.org/fhir/R4) before it is stored. The tests validate every delivered report again, and check that a malformed one fails.
- Scripted faults: a lab timeout (dead-lettered order), a duplicate webhook, a result for an unknown order.
- Web: React 18 and Vite in `web/`, served by the API from `web/dist`.
- Tests: Jest against a real PostgreSQL (`npm test` needs `PGHOST`, `PGUSER`, `PGPASSWORD`, `PGDATABASE` or the same defaults libpq reads), Vitest for the web helpers. CI lists the database in `ci-services`.
- Container: one image, PostgreSQL runs inside it on a unix socket with its data in `/data`, state is rebuilt on start (`DEMO_RESET_DB=1`). `Dockerfile` is arm64-buildable, runs as a non-root user and listens on `$PORT`.

## Run it

```
export PGHOST=... PGUSER=... PGPASSWORD=... PGDATABASE=...
npm ci && npm --prefix web ci
npm run build && npm start        # http://<host>:8080
npm test && npm --prefix web test
```

## Not claimed

Real patients, real labs, real EHR connections, clinical decision support, SOC 2, HIPAA compliance, or production use of NestJS and GraphQL.
