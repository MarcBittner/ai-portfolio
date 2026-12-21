# fhir-pas-service-engine

AI service engines have to meet an enterprise service bus and a payer's prior-authorization format. This demo shows three working pieces of that bridge for a fictional health plan:

1. **A bus adaptor that builds and validates FHIR PAS payloads.** An inbound bus event carrying a prior-authorization request is checked field by field, turned into a FHIR R4 collection Bundle with a `use=preauthorization` Claim, validated against the PAS elements, and published to the outbound topic. A bad request is dead-lettered with reasons. An incoming payer ClaimResponse is parsed into a normalized decision.
2. **A synchronous service engine for real-time letter generation.** A decision notice is produced inside the request: patient identifiers are redacted before the shared model sees anything, the model returns a small structured JSON narrative, a guardrail checks it, and the notice is rendered from decision facts. A deadline protects the caller; when the model is slow or its reply fails the guardrail, a deterministic notice is returned and labelled as such.
3. **An agent from configuration to production.** A candidate agent configuration is validated against a schema and tool registry, held behind an eval gate on labelled decision classes, checked by deploy smoke and canary requests, promoted as a revision, and can be rolled back. The same page shows per-request spans, latency percentiles, deterministic-path rate and alert rules.

The existing asynchronous Triage engine is shown beside the new synchronous engine: it queues the decision event and a worker drains it later, while the letter engine answers in the request.

All names, identifiers and clinical details are synthetic. Nothing is sent to a real payer or a real patient.

**Live:** https://fhir-pas-service-engine-demo.tanglement.ai

## Try it (about three minutes)

1. Press **1. Bus event → FHIR PAS bundle**. The validation checks, the outgoing Bundle and the X12 278 crosswalk appear, and the bus log shows the message on `pas.request.outbound`.
2. Press **2. Bad request → dead letter**. The request is missing a member id, has an invalid NPI, zero quantity, no diagnosis and no clinical note. Nothing goes to the payer; the dead-letter topic carries the field errors.
3. Pick a payer response (`approved`, `denied` or `pended`) and press **3. Payer response → decision** to see the normalized decision. Try **Send to async Triage queue** and **Drain triage worker** to compare the queued engine with the synchronous one.
4. Press **4. Letter (live model)**. The synchronous engine writes the notice, shows its spans and deadline, and labels which tier answered. The redacted payload shows that only the decision status, service description and plan reason were sent to the model.
5. Press **5. Slow model → deadline template**. A 3000 ms model is simulated against a 1200 ms deadline; the deterministic notice comes back inside the budget and is labelled as a template.
6. Press **6. Promote agent config → production**. Validation, the eval gate over labelled decision classes, and deploy checks run in order; revision 2 (v1.1.0) is promoted and answers a request. **Rollback** returns to revision 1. **Try broken config** shows a candidate refused at validation (blank prompt, unknown tool and route, PHI redaction off, zero deadline).

## Why it is built this way

- **Facts from code, wording from the model.** Member id, request id, codes, quantities, authorization reference and reason are inserted from the decision object. The model only writes a short plain-language summary and next steps, as JSON with a fixed shape.
- **PHI stays out of the prompt.** The model receives the decision status, the service description and the plan reason; names, member ids, dates and codes are never sent.
- **Guardrails reject rather than repair.** A reply that is not the required JSON, contains a long number or an amount, promises an outcome, or contradicts the decision is thrown away and the deterministic template is used instead.
- **A deadline is part of the engine contract.** The synchronous engine answers within its budget; the deterministic template is the floor, not an error path.
- **Promotion is gated.** Configuration validation, labelled eval cases, smoke and canary checks each run before a revision serves production traffic, and every step is logged.

## Run it

```bash
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q && ruff check src tests
uvicorn pas_engine.api:app --port 8080   # http://127.0.0.1:8080
```

Set `LLM_GATEWAY_URL` to a gateway exposing `POST /v1/chat/completions` (the shared gateway used in the deployed demo). Without it the page shows deterministic notices only and says so.

## Technical details

- Python 3.11, FastAPI, one static page, no database. State is in memory and resets on restart.
- `pas.py` builds the PAS Bundle (Claim, Patient, Coverage, Organization payer and provider, Practitioner), validates the elements this demo relies on, parses ClaimResponse bundles (X12 278 action codes A1 certified in total, A2 certified in part, A3 not certified, A4 pended), validates NPIs with a Luhn check over the 80840 prefix, and holds the X12 278 crosswalk. It is a simplified subset of the DaVinci PAS implementation guide, not a conformance test.
- `bus.py` is an in-memory service bus with topics, message envelopes, an idempotency key per event and dead-letter topics. The adaptor validates before building, validates the built Bundle, and publishes or dead-letters.
- `engines.py` holds the asynchronous `TriageEngine` (queue plus worker) and the synchronous `SyncLetterEngine` (PHI redaction, deadline-bounded model call, JSON parse, guardrail, deterministic letter render). `obs.py` collects per-request spans and rolling p50/p95, deterministic-path rate, guardrail reject rate and alert rules.
- `agentcfg.py` holds the configuration schema checks, the labelled eval gate, the deployment lifecycle (`draft → validated → staged → production`), revisions, rollback and production requests. The seeded revision 1 is v1.0.0; the candidate is v1.1.0.
- Endpoints: `GET /health`, `GET /api/samples`, `POST /api/adaptor/ingest`, `POST /api/adaptor/response`, `POST /api/engine/letter`, `POST /api/engine/triage`, `POST /api/engine/triage/drain`, `GET /api/agent/state`, `POST /api/agent/{validate,stage,promote,rollback,broken,reset,request}`, `GET /api/bus`, `GET /api/metrics`, `POST /api/reset`.
- The model is reached through the shared [llm-gateway](../llm-gateway) when `LLM_GATEWAY_URL` is set. The page shows the gateway tier label when a model answers.
- Container: `Dockerfile`, non-root, listens on `$PORT`, `GET /health`. Tests: `pytest`; lint: `ruff check`. CI runs the repository's `projects-ci` job (`ruff check src tests` and `pytest -q`).
