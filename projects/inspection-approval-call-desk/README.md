# inspection-approval-call-desk

When a dealership finishes a vehicle inspection, a voice call walks the customer through the findings and collects approvals, so a service advisor does not have to phone each one. This desk runs that flow on two sample repair orders: the call script, how each customer reply is understood, the write-back to the dealership system, and the numbers you would watch on a production system.

**Live:** https://inspection-approval-call-desk-demo.tanglement.ai · sample data only; nobody is called and no model is invoked.

## Try this (about three minutes)

1. **Place the default call.** Repair order `ro-4821` is selected with the reply "Yes, do the brakes." Press "Place the call". The agent opens with the most urgent finding (red first), the customer's reply is read as *approve*, and the agent moves to the next finding.
2. **Run the whole conversation.** Click the presets in order: ask the price of the tires, skip the tires, say yes to the wipers. The outcome becomes `partial_approval` with the approved total, and each agent turn shows its simulated latency against a 1,200 ms budget.
3. **Try the edge cases.** "I am driving, call me back after 5." ends the call and hands off to the advisor by text. "STOP calling me." opts out, and nothing is written to the dealership system. Tick "customer is at 2 a.m. local": the call is suppressed and a text is queued.
4. **Break the dealership API.** Tick "dealership API fails the first write" and place a call. The write-back shows HTTP 503 then 201 on the retry. Press "Place the same call again": the second write is ignored because the idempotency key is the same.
5. **Read the production view.** Below the call: calls recorded, slowest-turn p50 and p95, calls over the latency budget, and outcomes with the approved dollar total.

## Why it is built this way

- Opt-out is checked before any other intent, so "yes but stop calling me" ends the call.
- Calling hours are checked against the customer's local time before anything is dialled.
- The write-back to the dealership system carries an idempotency key built from the repair order and the decisions, so a retry or a repeated call never approves work twice.
- Intent handling is plain, ordered rules you can read and test. A model would replace `Intent::classify` behind the same interface; the rest (budget, retry, opt-out, logging) would not change.
- Latencies are simulated and deterministic so two runs compare. They are not measurements of a live model.

## Technical details

PHP 8.3 with Symfony HttpFoundation and Routing, SQL through PDO (SQLite here, plain SQL that runs on PostgreSQL), PHPUnit tests.

| Route | Purpose |
|---|---|
| `GET /api/inspections` | sample repair orders and reply presets |
| `POST /api/calls` | `{ro_id, replies[], utc_hour?, flaky_dms?}` runs one call and records it |
| `GET /api/metrics` | call counts, p50 and p95 slowest-turn latency, outcomes |
| `GET /health` | liveness |

```bash
cd projects/inspection-approval-call-desk
composer install
php -S 127.0.0.1:8080 -t public public/index.php
vendor/bin/phpunit
```
