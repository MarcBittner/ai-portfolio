# recruiting-workflow-run-triage

An AI recruiting platform runs long, multi-step workflows per customer: source candidates, enrich profiles, sync to the customer's ATS, send outreach, screen. Workers die, providers rate-limit, and one customer's run can write into another customer's data. The cheap fix (retry) can email a candidate twice, create a second ATS record, or make a tenant leak worse. This page takes one run's event log and produces one recovery action: retry, back off, mark done, merge a duplicate, or quarantine a write. A model proposes; code checks the activity log, the ATS writes and the tenant ids. Applying is simulated.

**Live:** https://recruiting-workflow-run-triage.demo.tanglement.ai · all data is generated and fictional; approving simulates the change.

## Try this (about three minutes)

1. **ATS sync timeout.** Press "Run it": the failure is transient and no write reached the ATS, so schedule it again under the same idempotency key. Press "Apply recovery (simulated)".
2. **Worker died after the outreach went out.** The email already reached the candidate; the safe action is to mark the activity done, not retry it.
3. **Duplicate ATS record.** One idempotency key has two writes; merge the second record into the first.
4. **Rate limited.** The ATS says retry after 90 s; re-queue after exactly that delay, on this tenant's lane only.
5. **Cross-tenant write.** A write landed under another tenant's id; quarantine the record and pause the run.
6. **Clean run.** Nothing to recover; the page says so instead of inventing an action.
7. **Bad proposals.** Seven unsafe recoveries (retry after a send, merging the wrong record, retrying a 429 at once, the wrong delay, retrying a cross-tenant write, a log line that does not exist, the wrong activity). Each is rejected with the reason.

## Why it is built this way

- In a workflow with external side effects the dangerous default is retry; the log already says which activities may be repeated.
- Multi-tenant data is a rule, not a hope: every write is compared with the run's tenant before any action is allowed.
- Every cited event id is checked against the log, so a recovery cannot rest on evidence that does not exist.

## Run it locally

```bash
cd projects/recruiting-workflow-run-triage
pip install -e ".[dev]"
PYTHONPATH=src uvicorn gate.api:app --port 8080
PYTHONPATH=src python -m gate.evaluate      # exits 1 if the gate fails
pytest -q
```

Set `LLM_GATEWAY_URL` to turn on "Ask the model first". Everything else is identical without it.

## Technical details

- **Stack:** Python 3.11, FastAPI, one static page. State is in memory; 256 MB container, `GET /health`, `$PORT`.
- **Rules** (`domain.py`): foreign-tenant write first, then a duplicate idempotency key on ATS writes, then a side effect logged for the failed activity, then a 429 with its retry-after, then a transient failure.
- **Verifier:** events exist, action, activity, target record, delay and the deciding events all equal the values re-derived from the log.
- **Scope:** synthetic logs shaped like a Temporal or Celery workflow history (activity ok/fail, side effect, ATS write, attempt counts); no real queue, database or ATS is called.
- **Model** (`llm.py`): `POST {LLM_GATEWAY_URL}/v1/chat/completions`; the `offline` tier counts as no answer and the page says so. A reply must be one JSON object; anything else falls back to the deterministic answer.
- **Eval** (`evaluate.py`): every case plus every bad proposal, offline. Gate: all pass. The cases are authored for this repo, so the eval gates the rules, not accuracy on real data.
- **API:** `GET /health`, `/api/meta`, `/api/cases`, `POST /api/run`, `/api/decide` (409 on a second decision), `GET`/`POST /api/bad-proposals`, `GET /api/audit`, `/api/eval`.
- **Limits:** approving simulates the change; restart clears the audit list.
