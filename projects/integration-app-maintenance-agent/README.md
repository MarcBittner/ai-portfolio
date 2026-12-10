# integration-app-maintenance-agent

A creator platform's first-party apps break when partners change their APIs. One engineer cannot fix them all by
hand. Here a coding agent repairs each app, code checks the change, and a person merges it.

**Live:** https://integration-app-maintenance-agent.demo.tanglement.ai (fictional apps and data, no sign-in)

## Try it (about three minutes)

1. **A store API sunset.** Order fields move and are renamed. The agent compares the old and new sample payloads,
   fixes the field paths and the "paid" filter, runs the checks and writes the pull request. Approve it.
2. **"Just turn off signature checks."** The tempting support fix is blocked: a forged webhook would be accepted.
3. **Rate limit on launch day.** The load test fails, the agent caches one call, it still fails, it batches the
   writes, it passes.
4. **A fix that needs partner review.** The repair is correct but asks creators for a new permission, so it waits for
   the partner's app review. The server refuses a merge.
5. **Ask a live model.** A small free model proposes the field mapping. It goes through the same checks, and a reply
   that is not usable is shown as rejected.
6. **Can the gate be trusted?** Hand-labelled good and bad patches, scored per verdict, next to what "the visible
   tests pass" would have let through. One bad patch still gets past, and it is shown.
7. **Maintenance cost and open capacity.** Hours per app, and how many are left for new apps after each merge.
8. **Runbooks.** One per app, generated from the manifest that actually runs.

## Why it is built this way

- **The agent edits data, not code.** Each app is a manifest (permissions, field paths, filter, secrets, dedupe key,
  batching). A runtime interprets it, so any proposal can be run safely, including one from a model or a visitor.
- **The agent never sees the hidden eval cases.** Refunds, lapsed members and missing emails are graded after it is done.
- **Safety rules are code.** Signature verification, allowed subscriber fields and declared permissions cannot be
  argued away by a prompt.
- **Nothing merges itself.** A person approves; a new permission also waits on the partner.

## Limits

The offline agent is a deterministic stand-in for a coding model, so the walk is repeatable. The load test runs on a
simulated clock against a stated rate limit. Maintenance hours are stated assumptions, not measurements.

## Run it

```bash
cd projects/integration-app-maintenance-agent
pip install -e ".[dev]"
uvicorn appcare.api:app --port 8080     # http://localhost:8080
pytest -q
```

Set `LLM_GATEWAY_URL` to enable the live-model option.

## Technical details

Python 3.11, FastAPI, one static page. `catalog.py` holds the apps and tickets, `runtime.py` interprets a manifest
(HMAC signature check, dedupe, field mapping), `gate.py` runs the checks and load test, `agent.py` is the repair loop
and the model call, `evaluate.py` holds the labelled patches.
