# cat-property-bind-workflow

Binding homeowners cover in catastrophe country takes a premium, holds capacity in a county and
issues a policy. It has to finish exactly once or leave nothing behind, even when a partner retries,
a system is down, or a storm is named halfway through. This service runs each bind as a Temporal
workflow behind a Spring Boot API. All data and rating factors are made up.

Live demo: <https://cat-property-bind-workflow-demo.tanglement.dev> (the first load can take a minute while it wakes)

## Try it (about three minutes)

1. **Quote** a home in Charleston. The page shows each rating factor behind the premium.
2. **Bind** with *Payment times out after the money is taken*. Temporal retries the step with the
   same idempotency key, so the home is charged once.
3. Press **Partner retries the same request**. The first result comes back; no second workflow runs.
4. Quote again and bind with *A storm is named while payment is in flight*. The moratorium is checked
   again before issue, the premium is refunded and the capacity is released. Reset afterwards.
5. Choose Galveston and bind five times. The fifth is declined for capacity before any money moves.

## Why it is built this way

- **One owner for the whole bind.** The workflow holds the state, so "where is this bind" has one answer.
- **Undo, don't strand.** Each step that changes something registers its reversal first (a saga).
- **Gate twice.** A moratorium can start between the first check and policy issue.
- **Keys everywhere.** The workflow id comes from the caller's `Idempotency-Key`, and payment and
  policy calls carry the same key.

## Technical details

Java 21, Spring Boot 3.3, Temporal Java SDK 1.27.

| Endpoint | Purpose |
|---|---|
| `POST /api/quotes` | rate a home |
| `POST /api/binds` (header `Idempotency-Key`) | run or return the bind workflow |
| `GET /api/exposure` | capacity and moratorium per county |
| `POST /api/moratorium/{county}?on=true` | suspend or reopen binding |
| `GET /health` | liveness |

The hosted demo uses the Temporal SDK's in-memory server, so workflow history is lost on restart.
Set `TEMPORAL_ADDRESS=host:7233` to use a real Temporal server. Payment processor, policy system and
capacity book are in-memory stand-ins.

```sh
gradle test
docker build -t cat-bind . && docker run -p 8080:8080 cat-bind
```
