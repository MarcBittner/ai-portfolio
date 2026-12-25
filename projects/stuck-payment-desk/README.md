# Payments that got no answer

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://stuck-payment-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Go](https://img.shields.io/badge/Go-00ADD8?logo=go&logoColor=white)](https://go.dev/)
[![Redis](https://img.shields.io/badge/Redis-DC382D?logo=redis&logoColor=white)](https://redis.io/)

A shop asks a wallet or bank to take a customer's money and no answer comes back. Charging again may
take the money twice, and giving up may ship nothing to someone who paid. This payments service keeps
the payment open so that someone can ask the provider what happened.

**Live demo: [stuck-payment-desk-demo.tanglement.dev](https://stuck-payment-desk-demo.tanglement.dev)**

The providers, the fraud vendor and all data are invented.

![The payment list and the history of one payment](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/stuck-payment-desk/docs/main.webp)

## Try it

The demo is shared by all visitors, so start with **Reset sample data**.

1. Press **Reset sample data**, then click order "ORD-1042". It is waiting on the provider and its history shows the timeout.
2. Press **Ask provider for status**. It turns to succeeded and the history shows the ledger entry.
3. Under **Take a payment**, set **Method** to **Mobile wallet** and **What goes wrong** to **Provider times out after charging**. Press **Pay**, then **Send same request again**. The second answer carries the same payment id and the header `Idempotent-Replay: true`.
4. Click order "ORD-1044", a bank transfer, and press **Deliver success webhook twice**. The message reads "applied, then duplicate".
5. Press **Run 200 orders with retries**. The result counts the payments created, the retries and the orders charged twice.

## What it does

| Part | What it does |
|---|---|
| Payments | Lists recent orders with their status, those waiting on someone first |
| Take a payment | Sends a payment with a chosen failure |
| Pick a payment to see what happened | Shows the history of one payment, with the id of the call behind each line |
| Retries under load | Sends many orders, some of them twice at once |
| API calls | Shows the latest logged POST calls with status and error code |

## Why it is built this way

- **One key, one payment.** The database has a unique idempotency key. Redis only turns an early retry away, so the key still holds if Redis is unreachable.
- **A timeout is not a failure.** A payment whose provider did not answer stays open until someone asks for its status or the provider sends a webhook.
- **The ledger moves with the status.** The status change and the ledger entry are written in one database transaction.
- **A slow fraud vendor gets a limit.** If it has not answered in 150 ms, a payment up to PKR 5,000 goes on.

![A bank transfer after the same webhook arrived twice](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/stuck-payment-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[Payments API in Go]
  A --> F[Fraud check, simulated]
  A --> P[Providers, simulated]
  A --> D[(MariaDB)]
  A --> R[(Redis)]
  P -.-> D
```

## Stack

| Part | Choice |
|---|---|
| Server | Go standard `net/http` |
| Database | MariaDB through the Go MySQL driver |
| Cache | Redis, for the retry lock and the call list |
| Page | One HTML file with its script, built into the binary |

## Run it

Needs Go 1.22 or newer, Docker, and free ports 3306, 6379 and 8080.

```bash
git clone https://github.com/MarcBittner/ai-portfolio.git
cd ai-portfolio/projects/stuck-payment-desk
docker run -d -e MARIADB_ROOT_PASSWORD=ci -e MARIADB_DATABASE=app -p 127.0.0.1:3306:3306 mariadb:11
docker run -d -p 127.0.0.1:6379:6379 redis:7
export MYSQL_DSN="root:ci@tcp(127.0.0.1:3306)/app"
go test ./...
go run .   # then open http://localhost:8080
```

## Technical details

**API.** `POST /v1/payments` needs an `Idempotency-Key` header. The same key with different details is refused. Amounts are in paisa.

**Webhooks.** `X-Signature` is an HMAC of the body. A repeated or late event does not change the status. The signing key is made at start.

**Known fault.** A status request sent while the fraud check is still running marks the payment failed. A card payment of PKR 5,000 or less is then charged anyway.

**Limits.** The demo stops taking new payments at about 3,000. There are no real providers, merchant sign-in, refunds or currencies other than PKR.

**Tests.** They run against a real database and Redis: timeout then status request, lost request, retries at once, key reuse, slow fraud vendor, webhooks and a burst of orders. They need `MYSQL_DSN`.
