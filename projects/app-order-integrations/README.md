# Every ticket order gets through, even when a service is down

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://app-order-integrations-demo.tanglement.dev

![outside services, sales controls and a status note for the client](docs/screenshot.png)

A ticket app depends on other companies to charge the card, email the ticket and send a push notification. When one of them is slow or down, buyers see errors or pay twice. This demo is the app's backend: it saves the order first, delivers each step when the service can take it, and says plainly when something is falling behind. All buyers and money are invented.

## Try it

The first load after a quiet period can take a minute.

1. Press **Reset demo**. Under **Ticket email** choose **Down**, then press **Buy a ticket**. The buyer is confirmed at once and the email waits. After about 8 seconds the card says **Falling behind**.
2. Press **Write client update** to get a short status note. Then choose **Working** under **Ticket email**: the waiting count returns to 0.
3. Under **Payments** choose **Works, reply gets lost**. Tick **Old way: call services during checkout** and press **Buy a ticket**. Checkout fails, and **buyers charged twice** goes to 1.
4. Untick **Old way** and press **Buy a ticket**. The buyer is confirmed. Now choose **Working** under **Payments**: that order is charged once, and **repeat calls the services ignored** goes up.
5. Choose **Slow** under **Ticket email** and press **Sell 100 at once**. Tick **Old way** and press it again. Compare the two checkout times in the message.

## Why it is built this way

- The order and its first step are saved in one database transaction, then a worker does the calls. Checkout time does not depend on the outside services.
- Every call carries a key that stays the same across retries. A service that honours the key does the work once, even when its reply was lost. Delivery is at least once; the key is what stops a second charge.
- Outages are retried with growing delays, and after three failures in a row the worker tries one call at a time. A refusal, such as a mistyped email address, waits for a person instead (**Buy with a mistyped email**, then **Fix email**).
- Cancelling while a charge is in doubt keeps retrying the charge until the answer is known, then refunds it.

## Technical details

- Node.js 22, TypeScript, Fastify, PostgreSQL through `pg` with parameterised SQL. The page is plain HTML and JavaScript.
- `POST /api/orders` accepts `buyer`, `email`, `cents` and an optional `Idempotency-Key` header. `POST /api/orders/:id/cancel` cancels and refunds.
- The queue is a table claimed with `for update skip locked`. A step left unfinished by a crashed process is picked up again after 10 seconds.
- The three outside services are stand-ins inside the same process, called over HTTP.
- One Docker image. It starts its own PostgreSQL, or uses `DATABASE_URL` when set. Data resets on restart, and visitors share it.
- Tests use a real PostgreSQL and run in CI: repeated requests, lost replies, an outage and recovery, restart mid-send, refused address, cancel and refund, and the double charge of the old way.
- Not included: sign-in, real vendor accounts, webhooks from vendors, schema migrations.

```sh
docker build -t app-order-integrations . && docker run -p 8080:8080 app-order-integrations
```
