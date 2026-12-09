# renewal-design-failure-mode-gate

A design doc for a subscription-renewal service gets a failure-mode review before anyone builds it. A model lists the failure modes it sees; code re-derives every finding (rule and line number) from written reliability rules and rejects a review that misses one, invents one or gets the verdict wrong. Sending the review is simulated.

**Live:** https://renewal-design-failure-mode-gate.demo.tanglement.ai · all documents shown are made up.

## Try this (about three minutes)

1. **Nightly renewals, retried on failure.** Press "Run it": the provider call has no timeout (line 3) and retries immediately, 10 times (line 4). Each comes with the change to request. Verdict: request changes.
2. **One region and a plan-column backfill.** A single-region database on the renewal path, and a 4M-row backfill with no rollback.
3. **Monday launch and a dunning job that replays.** Everything ships to all customers at once; a job that re-runs after a crash charges the card again.
4. **A design that already handles these.** Nothing fires, so nothing is sent back.
5. **Bad reviews.** Five wrong reviews (approve a retry storm, right mode on the wrong line, an invented finding, a missed replay, a backfill waved through). Each is rejected with the reason.

## Why it is built this way

- Failure modes found in a design review cost a sentence to fix; the same ones found in production cost an incident. The rules are written down and checkable, so the review does not depend on who is on call.
- A model's list is only useful if each item points at the right line, so lines are verified, not just rule names.
- Every request names the change and goes on the game-day list, so a fix is exercised before launch.

## Run it locally

```bash
cd projects/renewal-design-failure-mode-gate
pip install -e ".[dev]"
PYTHONPATH=src uvicorn gate.api:app --port 8080
PYTHONPATH=src python -m gate.evaluate      # exits 1 if the gate fails
pytest -q
```

Set `LLM_GATEWAY_URL` to turn on "Ask the model first". Everything else is identical without it.

## Technical details

- **Stack:** Python 3.11, FastAPI, one static page. State is in memory; 256 MB container, `GET /health`, `$PORT`.
- **Rules** (`domain.py`): F1 retries without backoff, F2 single-region dependency, F3 migration or backfill without rollback, F4 rollout to all customers at once, F5 external wait with no timeout, F6 re-runnable job with no idempotency key.
- **Verifier:** findings well formed, lines exist, no invented findings, no missed findings, verdict equals the one the findings imply.
- **Shared model:** the review comes from the shared gateway; the UI labels the tier that answered, and falls back to the rule-derived review when the reply is unusable.
