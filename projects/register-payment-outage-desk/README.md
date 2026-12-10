# Register payment outage desk

A shop's card processor starts failing at lunchtime. This shows a checkout that keeps the line moving and never charges a customer twice.

**Live:** https://register-payment-outage-desk.demo.tanglement.ai (synthetic data, no sign-in)

## Try it (about three minutes)

1. The page opens on a finished run: 90 sales, a 12 minute outage, nobody charged twice.
2. Untick **Retry with the same idempotency key**. The same outage now double charges customers. Click a red row to see the two requests that both took money.
3. Tick it again and untick **Treat a timeout as "unknown"**. Switching to the backup processor after a timeout double charges a different set of people.
4. Change the offline limit. A higher limit releases more goods before payment is settled; $0 sends those customers to cash.
5. Under **A processor error nobody has seen before**, click a sample or type your own. A model classifies it, and fixed rules decide whether to believe it.

## Why it is built this way

- A timeout is not a failure. The processor may have taken the money and lost the reply, so the only safe moves are to retry with the same key or to look the charge up.
- Switching processors is allowed only when the first one provably did nothing: the connection was refused or it said it did not accept the request.
- Unsettled sales are reconciled against the processor's own record after it recovers.
- The model is useful for error text that no rule anticipated, but it is only allowed to make the register more careful.

## Technical details

- Python 3.11, FastAPI, one static page. No database; each run is computed from a seed.
- `src/regpay/sim.py` holds the two processors, the register's decision logic and reconciliation.
- `src/regpay/triage.py` holds the rules, the model call and the check between them. The model is reached through a shared gateway (`LLM_GATEWAY_URL`); without one the page says "rules only".
- Tests run 200 seeds at three offline limits and require every card sale to be charged exactly once.
- The processors are simulated. A real one also needs a durable outbox on the register, key expiry handling and a void path that can itself fail.

```bash
pip install -e '.[dev]'
ruff check src tests && pytest -q
uvicorn regpay.api:app --app-dir src --port 8080
```
