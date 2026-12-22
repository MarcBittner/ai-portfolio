# stuck-payment-desk

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://stuck-payment-desk-demo.tanglement.dev

![A wallet payment waiting on the provider, with its history](docs/screenshot.png)

A shop asks a mobile wallet or a bank to take a customer's money, and no answer comes back. Did the customer pay? Charging again may take the money twice. Giving up may ship nothing to someone who paid. This payments service keeps such a payment open, shows everything that happened to it, and settles it by asking the provider instead of charging again. The providers, the fraud vendor and all data are invented.

## Try it

1. Press **Reset sample data**. Then click order **ORD-1042**. It reads **Waiting on provider** and its history shows the timeout.
2. Press **Ask provider for status**. The order turns to **Succeeded** and the history shows the ledger entry.
3. Under **Take a payment**, set **Method** to *Mobile wallet* and **What goes wrong** to *Provider times out after charging*. Press **Pay**, then **Send same request again**. The second answer carries the same payment id and `Idempotent-Replay: true`.
4. Click order **ORD-1044**, a bank transfer, and press **Deliver success webhook twice**. The message reads *applied, then duplicate*.
5. Press **Run 200 orders with retries**. The result counts the payments created, the retries that charged nothing, and **0 orders charged twice**.

## Why it is built this way

- The unique key in MySQL guarantees one payment per idempotency key. Redis only turns an early retry away, so losing Redis cannot cause a second charge.
- A provider timeout is its own state, not a failure. Only the provider's answer moves it to succeeded or not charged.
- The ledger is written in the same database transaction as the status change, so a payment cannot succeed without being posted, or be posted twice.
- When the fraud vendor does not answer within 150 ms, payments up to PKR 5,000 go through and larger ones wait for a person. A slow vendor then neither stops checkout nor waves through large sums.

## Technical details

- Go 1.22 standard library HTTP server, MySQL protocol (MariaDB 11) through `database/sql`, Redis for the retry lock and the recent API call list. Plain HTML and JavaScript page.
- A new payment method implements the `Method` interface in `providers.go` (`Info`, `Charge`, `Inquire`) and is added to `newMethods`. A fraud vendor implements `FraudVendor`.
- API: `GET /v1/methods`, `POST /v1/payments` (needs `Idempotency-Key`), `GET /v1/payments`, `GET /v1/payments/{id}`, `POST /v1/payments/{id}/inquiry`, `POST /v1/payments/{id}/review`, `POST /v1/webhooks/provider`. Amounts are in paisa.
- Every error has a `code`, a `message`, a `hint` that says what to do, and a `request_id`. Each line of a payment history carries the id of the call that caused it.
- Webhooks are signed: `X-Signature` is the HMAC-SHA256 of the body `{"event_id":"…","payment_id":"…","outcome":"approved"}`. A repeated or late event changes nothing. The signing key is made at start and only the built-in provider simulator holds it.
- A retry with the same key returns the payment as it is now. The same key with different details is refused.
- Tests run against real MySQL and Redis: timeout then inquiry, lost request, 20 retries at once, key reuse, slow fraud vendor, five reviewers at once, duplicate and late webhooks, and a burst of 100 orders.
- Not included: real providers, merchant sign-in, refunds, currencies other than PKR, schema migrations. Data resets on restart and visitors share it.

```sh
docker build -t stuck-payment-desk . && docker run -p 8080:8080 stuck-payment-desk
```
