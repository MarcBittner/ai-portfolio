# Endpoint diagnosis grounding gate

Can you trust an AI assistant's diagnosis of a broken device, and what is it allowed to do about it? This demo answers both questions for a fleet of conference codecs, wall displays, badge readers and HVAC controllers.

Live demo: see the project's DEMO link on the portfolio index. Run it locally with `pip install -e .[dev]` and `uvicorn endpoint_diagnosis_grounding_gate.api:app`.

## What you can do

1. **Ask about a device.** The assistant retrieves from product docs and reads the device's telemetry. Each claim cites its sources, and a verifier re-checks every citation against the data. A stale device, an unknown device, or a request for a password gets a refusal with the reason.
2. **See the action boundary.** The assistant proposes one action. A deterministic policy, not the model, decides: run automatically, needs one or two approvers, or denied (for example a reboot during a live call). Every attempt is written to a hash-chained audit log you can verify.
3. **Gate a release.** The same 14 cases run against three releases and score groundedness, hallucination, refusal calibration and action accuracy. A release that loosened its refusals is blocked, with the cases that regressed named.

## Technical details

- Python 3.11, FastAPI, no model call: the reasoner is rule-based so results are reproducible and CI needs no key. The reasoner is the part you would swap for an LLM; the retriever, verifier, policy and eval harness do not change.
- Retrieval: BM25 over doc chunks, fused with a structured telemetry lookup by device id.
- Verifier: a claim is supported only if every cited telemetry id exists and matches the claimed value, and every cited doc was retrieved and its threshold rule fires on that device.
- Policy: action registry with tiers (low, medium, high, forbidden); the server recomputes the verdict on every `/api/act`, never trusting the client.
- Audit: SHA-256 chain over canonical JSON entries; `/api/audit` re-verifies it.
- Gates: groundedness ≥ 0.95, hallucination ≤ 0.02, refusal calibration ≥ 0.90, action accuracy ≥ 0.90.
- Endpoints: `GET /health`, `/api/devices`, `/api/eval`, `/api/audit`; `POST /api/diagnose`, `/api/act`.
- Tests: `pytest` (core and API).
