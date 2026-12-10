# agent-mandate-cryptogram-api

A payment API for AI agents that buy things on a person's behalf. The person signs a mandate (which merchants, how much, for how long). The agent asks to buy; code checks the mandate; an approved purchase gets a cryptogram that works once, for that merchant and that amount, for two minutes. The agent never sees the card number.

**Live:** https://agent-mandate-cryptogram-api.demo.tanglement.ai (simulated card network, test card, fictional merchants)

## Try this (about three minutes)

1. **Enroll card, sign the mandate.** One sentence of plain English becomes mandate terms. The test card is enrolled, the device attests, a one-time code is checked, an agent token is provisioned and the user's device signs the terms.
2. **Agent buys groceries.** All six mandate checks pass, a cryptogram is issued and the card network authorizes it.
3. **Page with a hidden instruction.** The merchant page tells the agent to buy a $500 gift card. The stand-in agent obeys. The mandate declines it.
4. **Bigger order, user confirms.** Over the amount the user asked to be consulted on, the purchase waits for a signature from their device.
5. **Steal the cryptogram.** Replaying it, raising the amount and moving it to another merchant all fail.
6. **Revoke the mandate.** The next purchase is declined.

The trace table shows each request with its trace id and outcome. The eval table runs 16 labelled attempts in five classes.

## Why it is built this way

- **The agent is not trusted.** A model can be talked into anything by text on a page, so it only proposes. It cannot approve, raise a limit or read a credential.
- **Approval is bound to exact terms.** The device signs the mandate and each stepped-up purchase; the cryptogram covers purchase, merchant, amount and expiry.
- **One request, one effect.** Creating a purchase needs an `Idempotency-Key`. A retry returns the first result; the same key with a different body is refused. Budget is reserved under a lock, so parallel requests cannot spend it twice.
- **The card number goes in once.** It lives in one module with no read method. Card-shaped digits are masked in logs and descriptions, and validation errors do not echo input.
- **A model reading the user's sentence can only tighten limits.** A number the user did not write, or a higher limit, is rejected and shown.

## Run locally

```
./run.sh setup && ./run.sh serve     # http://127.0.0.1:8083
./run.sh test && ./run.sh lint && ./run.sh eval
```

## Technical details

- Python, FastAPI, pydantic, one static page. The container runs Python 3.13; tests also run on 3.11. State is in memory, one wallet per browser session.
- API: `POST /v1/cards`, `/v1/cards/{id}/verify`, `/v1/mandates`, `/v1/mandates/{id}/approve`, `/v1/mandates/{id}/revoke`, `/v1/intents`, `/v1/intents/{id}/confirm`, `/v1/intents/{id}/cryptogram`, `/v1/network/authorize`. OpenAPI at `/docs`.
- `core.py` holds the state machine and the six mandate checks, `vault.py` the card number and the HMAC cryptogram, `agent.py` the two model calls and their validators.
- Each request records a span (trace id, span id, outcome, duration, masked attributes) and a counter served in Prometheus text format at `/metrics`, per session.
- Set `LLM_GATEWAY_URL` to use a model; without it the offline rules run and the page says so.
- Simulated or not built: device attestation is an HMAC with a per-card key, the one-time code is shown by a demo endpoint, the cryptogram is not a network cryptogram, spans are not exported through the OpenTelemetry SDK, there is no persistence or caller authentication.
