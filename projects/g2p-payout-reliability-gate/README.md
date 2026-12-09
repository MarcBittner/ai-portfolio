# g2p-payout-reliability-gate

![review screen](docs/screenshot.png)

A reliability gate for a digital-payments team that sends government-to-person payments (benefits, refunds, instant pay) over ACH, push-to-card, RTP and FedNow. It reads one row per payout flow and checks the practices that keep money right: idempotency keys so a retry cannot pay twice, retries with backoff, a ledger that always balances, reconciliation inside its target, identity verification, and a dead-letter queue for payouts that keep failing. A language model explains each problem in plain words; it never decides whether something is a problem, and nothing changes until a person approves it.

**Live:** https://g2p-payout-reliability-gate.demo.tanglement.ai. All data is synthetic (made-up payout flows, no real rails or people).

## Try it in three minutes

1. Press **Analyze the sample**. Six flows load and nine problems appear, ranked by a computed priority. Press **Explain** on any card: the label says which model wrote the sentence.
1. Find **No retry policy while payouts are failing** on state-benefit-batch. Type a name, press **Approve**, then **Apply (simulated)**. The finding disappears and the Audit tab shows two hash-chained entries. Press Apply before Approve on another card: it is refused.
2. Open **Payout has no idempotency key** on push-to-card-payout. It runs 12,000 payouts a day, so approval is blocked: the change needs a payout freeze window. The same finding on the 800-a-day RTP flow can be approved.
3. Pick the **edge cases** sample: exactly 10,000 payouts a day is already a freeze-window change, 9,999 is not; a failure rate of exactly 1.0 percent does not need a dead-letter queue, 1.01 does.
5. Open the **Eval** tab: per-rule precision and recall against hand-written answer keys, and whether every proposed fix really clears its finding without creating a new one.
6. Or paste your own list as JSON on **Bring your data**.

## Why it is built this way

- Code decides, the model narrates. Rules, priorities and gates are plain tested functions. The model's reply is shown only if every number in it appears in the facts; otherwise a template is shown and the label says so.
- Payment correctness is code: idempotency, ledger balance and reconciliation are checked rules, never something the model judges.
- High-volume flows are changed only in a freeze window, so the gate blocks the approval and says why.
- A fix is only offered if it verifies: the patched list is re-run through the same rules and must clear its finding without creating a new one.
- The demo runs with no model at all. The eval and the tests never call one.

## Run it

```bash
cd projects/g2p-payout-reliability-gate
pip install -e ".[dev]"
uvicorn payoutgate.api:app --port 8030      # open http://127.0.0.1:8030
pytest -q
python -m payoutgate.evaluate               # rewrites eval-report.md, exit 1 below the floors
```

Set `LLM_GATEWAY_URL` to an OpenAI-compatible gateway to get model explanations.

## Technical details

- **Input.** A JSON list of payout flows: `name`, `rail`, `volume_per_day`, `idempotency_key`, `retry_policy` (none, fixed or backoff), `failure_rate_pct`, `dead_letter`, `ledger_balanced`, `recon_lag_hours`, `recon_sla_hours`, `kyc_verified`.
- **Rules** (`engine.py`): `PAY-IDEM-001` no idempotency key, `PAY-RETRY-001` no retry with a failure rate above 0.5 percent, `PAY-LEDGER-001` unbalanced ledger, `PAY-RECON-001` reconciliation slower than target, `PAY-KYC-001` no identity verification, `PAY-DLQ-001` no dead-letter queue above 1 percent failures. Priority is severity times 10, plus one per 10,000 daily payouts for the idempotency rule.
- **Gate.** A missing idempotency key on a flow with 10,000 or more payouts a day cannot be approved here; it needs a payout freeze window.
- **Model path.** One call per finding to `{LLM_GATEWAY_URL}/v1/chat/completions`, `max_tokens` 60, visitor id forwarded. On a gateway error, an offline tier, or an ungrounded reply, the template is used.
- **Session state** is in memory (200 sessions, least recently used evicted). The audit log is a SHA-256 chain per session. Uploads are capped at 200 KB and 500 rows; the UI renders text with `textContent` only.
- **Eval** (`evaluate.py`, report in `eval-report.md`): three lists (main, clean, hold-out with exact limits); per-rule precision, recall and F1; fix re-verification. Floors: F1 0.95, fixes 100 percent. The tests also break a rule on purpose to prove the eval fails.
- **Limits.** Flow properties are inputs, not read from a live ledger or rail. No payment is made. Fixes are simulated changes to the list.
- **Stack.** Python 3.11, FastAPI, a single static page. One container, `$PORT`, `GET /health`, 192 MB.
