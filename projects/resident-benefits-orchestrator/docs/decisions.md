# Architecture decisions

## 1. Accept the move-in, then activate services from an outbox
Context: a move-in switches on up to four outside providers, any of which can be slow or down.
Decision: store the move-in and one outbox row per service together, reply, and let workers do the calls.
Consequence: the reply no longer waits on providers, and "ready" becomes a state a client has to read.
Rejected: calling providers inside the request (the sync chain in the demo).

## 2. One stable idempotency key per move-in and service
A lost reply looks the same as a failure. Reusing the key makes the retry safe.

## 3. Backoff plus a circuit breaker per provider
An outage at one provider must not burn retry budgets or worker time needed by the others.

## 4. Ports and adapters
`domain/` has no I/O. `app/` talks to providers and time through two interfaces (`ProviderPort`, `Clock`).
The demo plugs in simulated providers and a virtual clock; real HTTP adapters and a database outbox would
replace them without touching the domain.

## What this demo does not do
State is in memory and each run is independent. There is no real database, queue or provider.
The next step toward production is a Postgres outbox table claimed with `FOR UPDATE SKIP LOCKED`.

## Diagram
    move-in event -> accept (enrollment + outbox rows) -> reply
                              |
                        worker pool -> breaker -> provider (idempotency key)
                              |                        |
                         enrollment state  <-  ok / retry / needs a person
