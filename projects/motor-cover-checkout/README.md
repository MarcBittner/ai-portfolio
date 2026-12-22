# motor-cover-checkout

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://motor-cover-checkout-demo.tanglement.dev

![checkout screen with one buyer who paid and is not covered](docs/screenshot.png)

A driver buys car insurance on their phone. The money leaves the card, then something breaks: the payment notice never arrives, or the insurer does not answer. The driver has paid and may not be covered. This demo sells a policy end to end (quote, identity check, payment, policy) and shows how each of those failures is caught and finished, either with cover or with a refund. All names, insurers and money are invented.

## Try it

1. Press **Reset sample data**. The banner says **1 paid without confirmed cover**: Mei Ling Wong paid and the insurer timed out.
2. Press **Run recovery**. The banner drops to 0. Her **What happened** list shows the same policy being picked up, not a second one.
3. Under **New buyer** press **Get quotes**, then **Choose** next to Kapas Takaful, then **Check identity**.
4. In **What goes wrong** pick **Payment notice is lost** and press **Pay RM 958.65**. The money is charged but the order still says **ID checked**. Press **Run recovery** and it becomes **Covered**.
5. Repeat step 3 with another insurer, pick **Insurer is down**, pay, then press **Run recovery** twice. After the third attempt the order says **Refunded**.

## Why it is built this way

- The payment notice is only a hint. Recovery compares the gateway's charges with our orders, so a lost notice is found anyway.
- One charge and one policy per order are database keys, and the order row is locked while its state changes. A double click or a repeated notice has no second effect.
- No lock is held while the insurer is being called. A 30 second lease lets one caller try, and it expires if that caller dies.
- A timeout means "unknown", not "failed". The next attempt asks with the same order id, and any policy is cancelled before a refund.

## Technical details

- TypeScript throughout: React 18 front end, Node 22 HTTP server, PostgreSQL 15 through `pg` with parameterised SQL. `pg` is the only runtime dependency.
- `src/checkout.ts` holds the workflow, `src/sim.ts` the stand-ins for the payment gateway and the insurers, `src/http.ts` the API.
- Payment notices are HMAC signed and checked in constant time. ID numbers are kept as a keyed hash and the last four digits. Prices are set by the server.
- Every step is stored on the order and logged as one JSON line with its request id. `/metrics` reports the four checks in the banner.
- Tests (run in CI against a real PostgreSQL): pricing and state rules, concurrent double payment, lost notice, insurer timeout, refund after three attempts, forged webhook.
- One Docker image. It starts its own PostgreSQL, or uses `DATABASE_URL` when set. Data resets on restart, and visitors share it.
- Not included: real providers, buyer or staff sign-in, rate limits, schema migrations. The button stands for a job that a scheduler would run.

```sh
docker build -t motor-cover-checkout . && docker run -p 8080:8080 motor-cover-checkout
```
