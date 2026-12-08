# operator-run-console

A console for an AI operator that works a bank's card-dispute queue. You pick a case, watch the operator work it live, and approve or reject any refund over its limit. Every customer, card and policy is invented.

**Live:** https://operator-run-console.demo.tanglement.ai

## Try this (about three minutes)

1. **Simple refund.** Press **D-1001**. The operator opens the case on a simulated case screen, reads the transaction on a simulated banking screen, and the steps appear one by one. Notice the "redact" step: the customer's card number, email and name are replaced with placeholders, and only the placeholder text is ever sent to a model.
2. **Needs a human.** Press **D-1003** (a 742 dollar refund). The operator finds the refund policy, decides, and then stops: refunds above 500 dollars need a person. Press **Approve** and it posts the credit; run it again and press **Reject**, and no money moves and no note is written.
3. **Card block.** Press **D-1005**. The account has a compromise flag, so the card is blocked and a human reviews it whatever the amount.
4. **Declined dispute.** Press **D-1006**. The purchase used chip and PIN on the cardholder's known device, so the dispute is declined and the reason is explained.
5. **Audit.** After any run press **Verify audit chain**, then **Forge entry 2, then verify**. Changing one recorded action breaks the chain at that entry.
6. **Eval.** The table at the bottom runs the twelve labelled disputes through the decision rules with no model: verdict accuracy per dispute type, policy-citation recall, retrieval recall (is the deciding policy in the top three passages) and approval-gate accuracy.

## Why it is built this way

- **Code decides, the model writes.** The verdict, the cited policy numbers and the approval gate come from tested rules. The model drafts only the customer note. Its draft is checked: no personal data, no number except the amount and case reference, and it must not promise a refund the verdict does not grant. A draft that fails a check is shown as rejected and a template note is used, so the page tells you which one you are reading.
- **Personal data never reaches the model.** Redaction happens before retrieval and drafting; placeholders are swapped back only after the checks pass.
- **Money moves only through the gate.** The run waits on the WebSocket for a human decision; reject or a timeout ends the run with nothing executed.
- **The operator's actions are the product.** Each step streams to the browser as it happens and is written to a hash-chained log you can verify from the page.
- **Honest model label.** The note shows which model answered and on which tier. The shared free model is small, so a rejected draft is a normal outcome.

## Run it locally

```bash
cd projects/operator-run-console
pip install -e ".[dev]"
(cd frontend && npm install && npm run build) && STATIC_DIR=frontend/dist PYTHONPATH=src uvicorn operator_run.api:app --port 8080
pytest -q && ruff check src tests && python -m operator_run.evaluate
```

Set `LLM_GATEWAY_URL` to an OpenAI-compatible gateway to have a model write the customer note; without it the template note is used and the page says so.

## Technical details

- Backend: Python 3.11, FastAPI, one WebSocket endpoint `/ws/run` (client sends `{"case_id"}`, then `{"decision": "approve"|"reject"}`; server streams one JSON event per operator action). REST: `GET /api/cases`, `/api/policy`, `/api/eval`, `POST /api/verify`, `GET /health`.
- Frontend: React 18 and TypeScript (strict) built with Vite; one `useRun` hook owns the socket and the status machine (`idle`, `running`, `awaiting`, `done`, `error`). The only runtime dependencies are React and ReactDOM.
- `operator.py` is an async generator; the approval step awaits a callback, which the API wires to the socket. The model call runs in an executor so the stream stays responsive.
- Retrieval is BM25 over ten policy passages, in pure Python; the query is built from the dispute type and the case facts (fraud flag, chip and PIN, amount, age), not from the customer text.
- Redaction patterns: national ID, card numbers (15 and 16 digit), email, phone, plus the customer's name.
- Audit: SHA-256 over the canonical JSON of each entry plus the previous hash; `POST /api/verify` recomputes it.
- Note drafting uses `max_tokens=60`, which the shared gateway sends to its small CPU lane.
- Container: multi-stage (node build, then python:3.11-slim), non-root, `$PORT`, `GET /health`, 256 MB.
- Tests (`tests/`): decision rules and the 500 dollar boundary, fraud-flag precedence, redaction round trip, retrieval, audit tamper detection, draft checks, full runs with a stub gateway (model note accepted, bad note rejected, no gateway), approve and reject paths, a WebSocket round trip, the eval gate.
