# ERP order cutover desk

Moving a customer's orders from their storefront and order system into their ERP is the risky part of an implementation: the first real week of traffic produces forged calls, double deliveries, a flaky ERP and payloads that do not match the mapping. This desk shows how that cutover is controlled, and it only says "go-live" after each risk has been observed working.

## Try it (about 3 minutes)

1. Open the page and send a valid storefront order and a valid order-system order. Both land as the same order shape with an ERP reference.
2. Send a payload missing a mapped field. The reply names the exact missing path.
3. Press "Forged signature", then "Same event delivered twice", then "ERP fails twice, then recovers", then "ERP down for the whole retry budget".
4. Press "Replay dead letters". The parked order is delivered once and the ERP never holds a duplicate.
5. The go-live banner turns green only when all gates have been proven. Read the data back with the GraphQL button or `/api/orders`.

## Why it is built this way

- The signature is checked before anything is parsed, so a forged call has no side effects.
- The event id is the idempotency key; a repeat returns the stored result and creates no second ERP order.
- Retries are bounded; after that the order is parked, not lost, and replay is safe because of the same key.
- Source fields are mapped per system in one table, so onboarding another system is a new row.
- The ERP and the source systems are simulated in memory. State resets on restart. No language model is involved.

## Technical details

Python 3.11, FastAPI. `core.py` holds signing, mapping, delivery and gate logic; `gql.py` is a small GraphQL reader (`orders`, `order(id:)`); `api.py` has the routes and the page. Webhook routes: `POST /webhooks/{storefront|oms}` with an `X-Signature: sha256=<hmac>` header. Tests: `pytest` and `ruff` as in `pyproject.toml`.
