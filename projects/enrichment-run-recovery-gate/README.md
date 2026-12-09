# enrichment-run-recovery-gate

![Failed enrichment run to a safe recovery action](docs/screenshot.png)

An agentic research run fills a spreadsheet: per row it finds a contact, verifies an email, enriches the company, sends outreach and charges credits. When a step times out, a worker dies or a stream drops, the cheap fix (retry) can send the email twice or charge the row twice. This page takes the run's event log and produces one recovery action: retry, mark done, refund a duplicate, fail the row or resume the stream. A model proposes; code checks the side effects and the credit ledger. Applying is simulated.

**Live:** https://enrichment-run-recovery-gate.demo.tanglement.ai · all data is generated and fictional; approving simulates the change.

## Try this (about three minutes)

1. **Timeout before anything was sent.** Press "Run it": the failure is transient and no side effect exists, so retry the step with the same idempotency key. Press "Apply recovery (simulated)".
2. **The worker died after sending.** The email is already out; the safe action is to mark the step done, not retry it.
3. **Charged twice.** One idempotency key appears twice in the ledger; refund the second charge only.
4. **A 404 from the provider.** Permanent: fail the row and refund what it was charged.
5. **Stream dropped.** Only the browser disconnected; resume from the cursor, no re-run.
6. **Clean run.** The ledger balances; there is nothing to recover.
7. **Bad proposals.** Seven unsafe recoveries (retrying after a send, leaving or doubling a refund, retrying a 404, re-running research for a stream drop, a log line that does not exist, the wrong step). Each is rejected with the reason.

## Why it is built this way

- In a pipeline with external side effects the dangerous default is retry; the log already says which steps may be repeated.
- Credits are a ledger, so refunds are computed from the logged charges, not from the model's estimate.
- Every cited event id is checked against the log, so a recovery cannot rest on evidence that does not exist.

## Run it locally

```bash
cd projects/enrichment-run-recovery-gate
pip install -e ".[dev]"
PYTHONPATH=src uvicorn gate.api:app --port 8080
PYTHONPATH=src python -m gate.evaluate      # exits 1 if the gate fails
pytest -q
```

Set `LLM_GATEWAY_URL` to turn on "Ask the model first". Everything else is identical without it.

## Technical details

- **Stack:** Python 3.11, FastAPI, one static page. State is in memory; 256 MB container, `GET /health`, `$PORT`.
- **Rules** (`domain.py`): permanent error first, then duplicate idempotency key, then a side effect logged for the failed step, then a transient error, then a stream drop.
- **Verifier:** events exist, action, step, refund amount and the deciding events all equal the values re-derived from the log.
- **Scope:** synthetic logs shaped like a step-function workflow runner (step start, fail, ok, side effect, charge); no real queue, database or provider is called.
- **Model** (`llm.py`): `POST {LLM_GATEWAY_URL}/v1/chat/completions`; the `offline` tier counts as no answer and the page says so. A reply must be one JSON object; anything else falls back to the deterministic answer.
- **Eval** (`evaluate.py`): every case plus every bad proposal, offline. Gate: all pass. The cases are authored for this repo, so the eval gates the rules, not accuracy on real data.
- **API:** `GET /health`, `/api/meta`, `/api/cases`, `POST /api/run`, `/api/decide` (409 on a second decision), `GET`/`POST /api/bad-proposals`, `GET /api/audit`, `/api/eval`.
- **Limits:** approving simulates the change; restart clears the audit list.
