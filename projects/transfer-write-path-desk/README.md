# Transfer write path desk

A money transfer service in Java 21, Spring Boot and Postgres, with a page that breaks it five ways:
a retried request, a crash after the commit, a relay that delivers twice, eight transfers at once and a
request for another firm's account. Each guard can be switched off to see what it was holding back.

**Live demo: [transfer-write-path-desk-demo.tanglement.dev](https://transfer-write-path-desk-demo.tanglement.dev)**

All firms, households and amounts are made up, and no money moves.

## REST

| Method and path under `/api/sandboxes` | Does |
|---|---|
| `POST /` | a fresh set of made-up accounts |
| `GET /{s}` | accounts, transfers and the checks |
| `PUT /{s}/guards` | switches the five guards |
| `GET /{s}/accounts/{id}` | one account, header `X-Firm` |
| `POST /{s}/transfers` | headers `X-Firm`, `Idempotency-Key`; `X-Fault: crash-after-commit` |
| `POST /{s}/relay?crash=true` | publishes waiting events |
| `POST /{s}/burst` | 2 to 12 transfers at once |

## Limits

`X-Firm` stands in for sign-in. The message broker is a stand-in inside the same process, the crash is
simulated, and the demo runs as one container with its own Postgres, not on Kubernetes or AWS.

## Run

`docker build -t desk . && docker run -p 8080:8080 desk`. Tests: `gradle test` with `DATABASE_URL` set.
