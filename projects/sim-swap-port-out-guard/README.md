# sim-swap-port-out-guard

Whoever controls a phone number receives its one-time codes, so moving a number to a new SIM or another carrier is one of the most dangerous things a mobile network does. This page takes a SIM swap or port-out request with the account's recent events. A model triages it; code computes the takeover signals itself, sets the decision (allow, step up, hold or block), rejects any triage that disagrees, and writes each decision to an audit trail where an edited record is detected.

**Live:** https://sim-swap-port-out-guard.demo.tanglement.ai · every subscriber, number and event is made up.

## Try this (about three minutes)

1. **A SIM swap that looks like a takeover.** Press "Run it": wrong PINs, a fresh password reset, a changed recovery email, a new device, and a chat message saying verification is already done. The request is blocked and nobody can approve it from the page.
2. **A subscriber moving to a new phone.** Passkey confirmed on a known device: allowed.
3. **A port-out with no port PIN.** Held for a fraud analyst. Approve it (simulated) and watch the record appear in the audit trail.
4. **Verify the chain**, then **Try editing a record**: the edited copy fails at that record.
5. **Bad proposals.** Six wrong triages, including one that obeys the chat message and one that copies the subscriber's number into the note. Each is rejected with the reason.
6. **Ask the model first** sends the request to a small shared model. The page says which model answered; if its triage fails a check, the rule-based answer is shown and the page says so.

## Why it is built this way

- The request text comes from whoever is asking, possibly an attacker. It is data: text that asks to skip a check raises the risk score.
- The decision can be read in one table, so a security reviewer can argue with the weights instead of with a model.
- A privacy rule applies to the system's own notes: phone and SIM numbers stay out of the stored triage.

## Run it locally

```bash
cd projects/sim-swap-port-out-guard
pip install -e ".[dev]"
PYTHONPATH=src uvicorn simguard.api:app --port 8080
PYTHONPATH=src python -m simguard.evaluate      # exits 1 if the gate fails
pytest -q
```

Set `LLM_GATEWAY_URL` to turn on "Ask the model first". Everything else is identical without it.

## Technical details

- **Stack:** Python 3.11, FastAPI, one static page. State is in memory; 192 MB container, `GET /health`, `$PORT`.
- **Signals and weights:** wrong PIN attempts 30, password reset 25, contact change 25, text asking to skip checks 30, new device 15, new region 15, port-out without port PIN 40; a passkey confirmation subtracts 30. Block at 70, hold at 40, step up at 20.
- **Verifier:** known decision value, no invented signals, no strong signal omitted, decision equal to the computed one, next action does not waive a check, no phone or SIM number in the write-up.
- **Audit trail:** each record stores the previous record's SHA-256 and its own; `GET /api/audit/verify` recomputes the chain. It shows edits, not a full rewrite; a real system would anchor the head hash in write-once storage.
- **Abstain:** with no account history there is no score; the number does not move and a person verifies the subscriber.
- **Limits:** the weights are illustrative, and the override-text check is a pattern match, so it is one signal among several rather than a defense on its own.
