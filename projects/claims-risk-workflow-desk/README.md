# claims-risk-workflow-desk

A claims desk for a property and casualty insurer's high-cost claim risk program. Incoming claims carry structured fields (projected medical cost, lost days, prior claims) and an unstructured intake note written by a person. The desk scores each claim with a transparent risk rubric, asks a model to pull risk signals out of the note and accepts a signal only when its quote appears verbatim in the note, and imports a nightly claim feed through an asynchronous, event-driven worker that validates, enriches, scores and routes each claim to an early-intervention queue.

**Live:** https://claims-risk-workflow-desk-demo.tanglement.ai (synthetic claims and notes; the model is the shared free gateway and the page states which tier answered).

## Try it in three minutes

1. **Pick a claim.** `CLM-2041` is selected: a lumbar disc herniation, $128,000 projected medical cost, surgery recommended, attorney represented. The risk score and every driver with its points and evidence are shown. The intake note displays a masked phone number — PII is removed before display and before any model call.
2. **Read the note with AI.** The model returns a signal and the quote it relied on. Code checks the accepted code against the signal rubric and checks that the quote appears verbatim in the masked note; anything else is listed under rejected signals with the reason. The score is recomputed from the accepted signals, and the page names the reader and the gateway tier that answered.
3. **Start the claim-feed integration.** The POST returns `202 Accepted` immediately with a job id. A worker thread then runs receive → validate → enrich → score → route, streaming events on a timeline. One record (`CLM-2064`, projected medical cost missing) is dead-lettered; the three valid claims are scored and routed, and `claim.risk.scored` outbox events are written. Press the button again: the same idempotency key returns `200 OK` with the existing job instead of importing twice.
4. **Confirm or override.** Pick a routed action for the selected claim, confirm the recommendation or save an override with a reviewer name. The decision appears in the intervention queue and in the hash-chained audit log.
5. **Run checks.** The acceptance suite runs the quote guard, PII masking, deterministic scoring, idempotent feed job, dead-letter handling and audit-chain tamper check.

## What is real and what is simulated

- Real: the Django REST API, the Next.js/React/TypeScript front end, the risk rubric, the verbatim-quote validation, PII masking, the worker thread and its queue, idempotency by key, retries, dead-lettering, the outbox records, the hash-chained audit log and the checks.
- Model: the note reader calls the shared OpenAI-compatible gateway (`LLM_GATEWAY_URL`) and shows the tier label it returns. With no gateway configured, or when the gateway fails or rate-limits, the deterministic keyword rules reader runs and the page says so.
- Simulated: the claims and notes are invented; the feed worker's stage delays and its one transient timeout are simulated on a virtual pace so the async progress is visible; outbox events are recorded, not delivered to an external endpoint.

## Why it is built this way

- **Code decides the score.** The risk rubric is a fixed table of weighted drivers with thresholds. A model never sets a score; it can only propose note signals, and a signal becomes a driver only after the quote and code checks pass. Every driver shows its source and evidence, so a reviewer can audit it.
- **Verbatim quotes or nothing.** A reply that is not valid JSON, names an unknown signal code, duplicates a code or quotes text that is not in the note is rejected and shown as rejected. An optimistic model reply cannot add points on invented evidence.
- **Sensitive data is masked first.** Direct identifiers (SSN, phone, email) are replaced before the note is sent to the model and before it is rendered. Every read, queued job, completion and reviewer decision is appended to a hash-chained log, and the chain is re-verified on request.
- **Long-running imports do not block requests.** Submitting a feed job only enqueues it. The worker drains the queue, emits an event at each stage, retries a transient fault, dead-letters a bad record without failing the batch, and applies the same idempotency key once.
- **The page and the tests use the same code.** The in-page checks call the same rubric, validator, worker and audit code that the API uses.

## Run it

```bash
cd projects/claims-risk-workflow-desk
pip install -e ".[dev]"
# build the Next.js front end once (static export to frontend/out)
( cd frontend && npm install --no-audit --no-fund && npm run build )
PYTHONPATH=src python -m claimsdesk.evaluate          # exits 1 if any check fails
PYTHONPATH=src STATIC_SITE_DIR=$PWD/frontend/out \
  gunicorn claimsdesk.wsgi:application --bind 127.0.0.1:8080 --workers 1 --threads 6
# open http://127.0.0.1:8080
pytest -q
```

Set `LLM_GATEWAY_URL` to an OpenAI-compatible gateway to turn the model note reader on. Without it the rules reader runs and the page labels it.

## Technical details

| Part | Where |
|---|---|
| Risk rubric, bands, actions | `src/claimsdesk/risk.py` |
| Model and rules note readers, quote validation, gateway client | `src/claimsdesk/insights.py` |
| Async feed worker, idempotency, retries, dead-letter, outbox, in-memory desk | `src/claimsdesk/workflow.py` |
| Hash-chained audit log | `src/claimsdesk/audit.py` |
| PII masking | `src/claimsdesk/privacy.py` |
| Synthetic claims and feed batch | `src/claimsdesk/data.py` |
| Django REST views and routes | `src/claimsdesk/api.py`, `src/claimsdesk/urls.py` |
| Acceptance checks and CLI | `src/claimsdesk/evaluate.py` |
| Next.js 15 App Router front end (TypeScript, static export) | `frontend/` |

- Stack: Python 3.11, Django 5, Django REST Framework 3, gunicorn (1 worker, 6 threads, one process holds the in-memory desk); Next.js 15, React 19, TypeScript, static export served by Django.
- API: `GET /health`, `GET /api/claims`, `GET /api/claims/<id>`, `POST /api/claims/<id>/read-note` (`mode`: `auto` | `ai` | `rules`), `POST /api/claims/<id>/decision`, `GET /api/intervention-queue`, `POST /api/integrations/claim-feed` (`idempotency_key`), `GET /api/jobs`, `GET /api/jobs/<id>`, `GET /api/audit`, `POST /api/eval`.
- Risk rubric: projected medical cost up to +40, surgery recommended +18, attorney represented +12, prior claims up to +10, treatment gap up to +12, expected lost days up to +10, comorbidities up to +12, spinal or neurological injury +8, plus validated note signals (−8 to +15). 65 and up is high (nurse case manager call within 24h), 40 to 64 elevated (adjuster review within 5 days), below 40 low (routine queue). Scores are clamped to 0..100.
- Feed worker: one `queue.Queue` and one daemon worker thread per process; five stages; stage delays default to 0.7 s pacing (`CLAIMSDESK_PACE`); first valid record emits a simulated transient-timeout retry event; malformed rows are moved to the dead-letter queue with the reason; duplicate claim ids within a batch are dead-lettered; the same idempotency key returns the existing job.
- Container contract: `projects/claims-risk-workflow-desk/Dockerfile` builds the front end in a Node stage and serves the exported files from Django at `$PORT`; `GET /health` returns 200; non-root; writes nothing to disk (state lives in memory); `oracle.conf` requests 128 MB and 0.5 CPU.
- Tests: `tests/` covers rubric thresholds, PII redaction, quote acceptance and rejection, gateway tier labelling and rules fallback, worker stages, idempotency, dead-letter, decisions, audit tampering and the REST endpoints. CI runs `ruff check src tests`, `pytest -q`, and the front end `tsc --noEmit` and `next build`.
