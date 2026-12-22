# payment-api-incident-desk

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://payment-api-incident-desk-demo.tanglement.dev

![incident screen with 197 payments debited twice and all banks slowed](docs/screenshot.png)

A payments API moves money to banks and lenders for its customers. One of those lenders starts timing out. Borrowers are charged twice, and requests to every other bank begin to fail too. This demo lets an engineer find out why from the request logs, choose the fixes, and replay the same traffic to see whether they worked. All banks, accounts and figures are invented.

## Try it
1. Open the page. It has already replayed 30,000 requests with no fixes. Read **Payments debited twice** and **Failed requests (5xx)**.
2. Under **Log patterns for Harbor Student Loans**, click `debited_more_than_once`. The **Request trace** shows one payment timing out three times while the bank takes the money twice.
3. Under **Banks**, click **Bluefin Card Bank**. It did nothing wrong, yet its pattern is `no_free_connection`.
4. Under **Action items**, tick all three boxes and press **Replay with these fixes**. Double debits drop to 0 and each tile shows what it was before.
5. Press **Write incident notes** for a text summary with the evidence behind each action.

## Why it is built this way
- The replay calls the same request handler the HTTP API uses, so a fix that works in the replay is the code that serves a real request.
- Banks run on a simulated clock with a fixed random seed. Before and after see identical traffic, and only the fixes differ.
- All banks share one pool of outbound connections, because that is how one slow dependency takes down the healthy ones.
- While the breaker is open a payment is held (`202`) and not sent, since a payment that might already have gone through is worse than a late one.

## Technical details
- Node 22 and TypeScript. Express REST API: `GET /v1/accounts/{id}/liabilities` and `POST /v1/payments`, which requires an `Idempotency-Key` header. Each request writes one JSON log line.
- React 18 screen, bundled with esbuild. The chart is plain SVG.
- `src/api.ts` is the request path (idempotency, cache, circuit breaker, retries, connection pool). `src/replay.ts` generates traffic and `src/analyze.ts` turns the log into patterns and figures.
- Tests (`node --test`) cover the double debits and their fix, the breaker protecting healthy banks, and the API's idempotency and input checks.
- Not included: sign-in, a database, real bank connections or real payment rails. Data lives in memory. The requests-per-second figure on screen measures the handler alone, without network or disk.

```sh
docker build -t payment-api-incident-desk . && docker run -p 8080:8080 payment-api-incident-desk
```

Then try `curl localhost:8080/v1/accounts/acc_bluefin_1/liabilities`.
