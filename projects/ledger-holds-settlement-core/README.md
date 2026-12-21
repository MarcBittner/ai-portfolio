# ledger-holds-settlement-core

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/ci.yml)
[![Elixir 1.17](https://img.shields.io/badge/Elixir-1.17-4B275F?logo=elixir&logoColor=white)](https://elixir-lang.org/)
[![OTP 27](https://img.shields.io/badge/OTP-27-A90533?logo=erlang&logoColor=white)](https://www.erlang.org/)
[![Plug + Bandit](https://img.shields.io/badge/Plug%20%2B%20Bandit-HTTP-2f6f9f)](https://hexdocs.pm/plug/)
[![StreamData](https://img.shields.io/badge/StreamData-property%20tests-7b5ea7)](https://hexdocs.pm/stream_data/)

A small banking core where being right is the whole job: holds and settlement, limits, approvals with a second person, interest with no lost cents, statements that close on the live balance, signed webhooks in and out, and an exception queue for settlements that fail. Written in Elixir on OTP.

Money is whole cents in a double-entry log that is only ever added to. Seven invariants are recomputed from that log after every request, and random operation sequences try to break them.

## Try this

1. Open the page and press **1 Fund both accounts**. Two deposits post; the entries list shows balanced legs.
2. Press **2 Replay the same deposit**. Same idempotency key, same answer, nothing posted twice.
3. Press **3**: a $150 hold, then a $100 capture. Held funds drop out of *Available*; the other $50 stays held.
4. Press **4**: an overdraw is refused before anything is written.
5. Press **5** then **6**: a $250 transfer waits for approval; the requester approving it is refused, a second person posts it.
6. Press **7**: a tampered webhook signature is rejected, a failed settlement opens an exception, and a replayed event id is ignored.
7. Press **8**: retry the exception, accrue interest (twice for the same day, posted once) and deliver outbound webhooks (the first attempt fails, the retry succeeds).
8. Press **9**: 400 random operations on a fresh ledger, with every invariant checked after every step.

## What it covers

| Duty | Where |
|---|---|
| Holds and settlement, limits and approvals, interest and statements, exception handling | `lib/core/book.ex` |
| One writer for all changes, lock-free reads from ETS | `lib/core/ledger.ex` |
| API, signed inbound webhook, signed outbound events | `lib/core/router.ex`, `lib/core/webhook.ex` |
| Property tests over the invariants | `test/property_test.exs` |
| Constraints as PostgreSQL schema | `priv/schema.sql` |
| Decision records | `docs/decisions/` |

## Technical details

- Elixir 1.17 on OTP 27, Plug with Bandit, Jason. StreamData for the properties; no other test libraries.
- `Core.Book` is a pure struct. Each operation returns `{:ok, book, result}` or `{:error, reason}` and an error never changes the book. `Core.Ledger` is a GenServer that is the only writer and publishes each committed book to an ETS table for reads.
- Idempotency keys store the first result; a replay returns it with `replayed: true`. Captures, approvals and interest use derived keys, so each posts once.
- Interest is 4.50% APR on whole cents, with the sub-cent remainder carried per account and day.
- Webhooks are HMAC-SHA256 over the exact request bytes (`Core.RawBody` keeps them) and compared in constant time. Event ids are applied once. Set `WEBHOOK_SECRET` to change the shared secret.
- State lives in memory and resets on restart. `priv/schema.sql` is the PostgreSQL form of the same constraints (append-only entries, per-transaction zero sum, unique idempotency keys, hold bounds, approver differs from requester); it is not run by the demo.
- The four properties: every invariant holds after every step of any operation sequence; a repeated keyed operation changes nothing; no customer's available balance goes below zero; a rejected operation leaves the book as it was.

## Run locally

```bash
cd projects/ledger-holds-settlement-core
mix deps.get
mix test
mix run --no-halt     # http://127.0.0.1:8080
```

API: `GET /health`, `GET /api/state`, `POST /api/deposits`, `/api/transfers`, `/api/holds`, `/api/holds/:id/capture`, `/api/holds/:id/release`, `/api/approvals/:id/approve`, `/api/interest`, `/api/exceptions/:id/retry`, `POST /webhooks/processor` (header `x-signature`), `GET /api/statements/:account`, `GET /api/check?seed=1`.
