# Trading copilot: preview, confirm, audit

![trade-copilot-order-preview](docs/screenshot.png)

**Live demo: https://trade-copilot-order-preview.demo.tanglement.ai** (synthetic market and account)

A copilot that can place orders is only usable if a trader can trust every action it takes. This is a small version of the layer between the model and the order book: you type an order in plain words, the copilot streams what it is doing, and code produces an exact preview. Nothing is sent until you confirm it.

## Try it (about three minutes)

1. Press **Preview order**. Watch the tool calls stream in, then read the preview: value, buying power, position and each risk check, with the reason in plain words.
2. Press **Send it 5 times at once**. Five requests, one order. This is what a flaky mobile connection does.
3. Preview another order, press **Move prices +1.5%**, then **Confirm and send**. It is refused: you would be confirming a price that no longer exists.
4. Try the samples `buy 100 NOVA at 51` (price far from the market), `sell 500 NOVA` (more than you hold) and `buy some NOVA` (it asks how many instead of guessing).
5. Sign in as **read-only analyst** and try to confirm. Tick **Break the primary quote feed** to see two retries and the backup feed.
6. `buy 50 NOVA limit 40` rests in the market; **Cancel** it and the buying power comes back.
7. Press **Replay the log**, then **Edit a record, then replay**.
8. **Run the eval**, then switch a safeguard off and run it again: the gate fails and names the case.

## Why it is built this way

- **The model only reads the sentence.** It proposes side, quantity, instrument and price, and code accepts them only if you actually wrote them. If the model is slow, down or wrong, a rules parser answers and the screen says so.
- **The preview is arithmetic, not prose.** It is a pure function of the order, the quote and the account, so the same inputs always give the same preview and the same hash.
- **Confirming is not a tool the model has.** The copilot can read and preview. Only a person with trading rights can send, and only the exact preview they saw.
- **Retries are safe by construction.** The preview id is the idempotency key.
- **The log can be checked, not just read.** Entries are hash-chained, and replay recomputes every preview from its recorded inputs.

## Run locally

```bash
pip install -e '.[dev]'
uvicorn orderpreview.api:app --port 8000          # rules parser
LLM_GATEWAY_URL=https://llm-gateway.demo.tanglement.ai uvicorn orderpreview.api:app --port 8000
pytest -q
python -m orderpreview.evals                      # exits 1 if any case fails
```

## Technical details

Python 3.11, FastAPI, one static page. State is in memory, one session per browser tab.

| File | What it holds |
| --- | --- |
| `preview.py` | Pure preview and risk checks, integer cents |
| `intent.py` | Model call, schema check, grounding check, rules parser |
| `desk.py` | Streaming copilot turn, quote cache and retry, confirm, cancel, rate limit |
| `audit.py` | Hash-chained log and replay |
| `evals.py` | Labelled cases; each safeguard has a case that fails without it |
| `api.py` | HTTP API; the copilot turn streams as newline-delimited JSON |

Confirm checks, in order: role, preview hash, idempotency, risk result, expiry, market tick, account version. Idempotency comes before the staleness checks so that a retry arriving after a fill gets the original order back.

Not here: a real venue, persistence, authentication (the role picker stands in for it), partial fills, and margin beyond a simple 2:1 rule for shares and full payment for options. A production version would keep the log and idempotency keys in Postgres with a unique constraint.
