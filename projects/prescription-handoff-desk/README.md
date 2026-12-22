# prescription-handoff-desk

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://prescription-handoff-desk-demo.tanglement.dev

![prescription hand-off desk](docs/screenshot.png)

A telehealth brand sends a patient case, a clinician approves it, and a pharmacy has to fill it. Pharmacy APIs drop replies, go down and repeat themselves, which can mean two orders or none. This desk keeps it to one order, shows where each prescription is, and groups what failed with what to do about it. All patients, brands, clinicians and prescriptions are invented.

## Try it

1. Press **Reset sample data**, then **Send new case**, then **Send the same request again**. The first answer is `201`. The second is `200` with the same case id, so no second case exists.
2. Set **Pharmacy behaviour** to *Takes the order but the reply is lost*. Leave **Approve as** on Dr. Rivera and press **Approve and send** on case `NS-4411`. It shows **retrying**, and *Errors, grouped by cause* gains a timeout.
3. Press **Retry now**. The status turns **sent** and *Pharmacy received* reads *2 times, 1 order*.
4. Press **Pharmacy says shipped**, then **Pharmacy says filled**. The late "filled" is ignored and the status stays **shipped**. Then press **Approve and send** on `HW-9027`: Dr. Rivera is refused because the patient is in Florida.
5. Press **Run the query plan**. The queue query reads a handful of pages through `cases_waiting_idx`, against hundreds with index scans off, on 50,000 cases.

## Why it is built this way

- A partner must send an `Idempotency-Key`. A timed-out request can be sent again safely, and the same key with a different body is refused.
- Each prescription keeps one message id across every attempt. That is what lets the pharmacy recognise a resend.
- The approval is committed before the pharmacy is called. An outage delays the send and never undoes the clinician's decision.
- The queue has a partial index on waiting cases only. It stays small while the table of finished cases grows.

## Technical details

- PHP 8.3, Laravel 12, PostgreSQL 17, plain SQL where the plan or the lock matters. One HTML page calls the same JSON API.
- Partner API: `POST /api/v1/cases`, `GET /api/v1/cases`, `GET /api/v1/cases/{id}`, with an `X-Partner-Key` header (`demo-skin` or `demo-weight`). A partner sees only its own cases.
- Pharmacy webhook: `POST /api/v1/webhooks/pharmacy`, HMAC-SHA256 signed. Repeated events are ignored and status only moves forward.
- Failed sends back off and `php artisan deliveries:retry` resends the due ones; the container runs it every minute. Errors also go to stderr as JSON, ready for a log collector.
- PHPUnit feature tests run in CI against a real PostgreSQL: idempotency, partner isolation, retries, rejection, licensing, double approval, webhook order and signature, and the index in the query plan.
- Not included: clinician sign-in, a real pharmacy, a separate queue worker, schema migrations. Data resets on restart and visitors share it.

```sh
docker build -t prescription-handoff-desk . && docker run -p 8080:8080 prescription-handoff-desk
```
