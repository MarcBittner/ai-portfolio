# clinical-event-integration-gateway

A clinic's scheduling system sends webhooks (appointment booked, cancelled, referral received, lab result ready) to a CRM. The CRM is sometimes slow, sometimes flaky, sometimes down. This gateway sits between them: it checks each signature, drops re-sent events, retries with backoff, trips a circuit breaker when the CRM is clearly gone, and parks what it could not deliver so it can be replayed. A WebSocket streams every step to the page as it happens.

**Live:** https://clinical-event-integration-gateway-demo.tanglement.ai  (fictional patients, fictional data)

## Try this (about 3 minutes)

1. **Break the CRM.** Pick *flaky* and send 12 events. Every record is written, but the slowest events take over a second, and the p95 shows it. Pick *outage*: the breaker opens after four failures and the rest are parked in milliseconds instead of each burning three retries. Untick the breaker and compare mean latency.
2. **See a real integration bug.** Pick *slow* with "CRM honours an idempotency key" off. Our 400 ms timeout fires after the CRM already wrote the record, so the retry writes it again: the counter "written more than once" is not zero. Tick the key and it goes to zero.
3. **Size the cloud.** Press *Compare GCP, AWS, Azure* with PHI on, then off. Private networking, key management and the NAT gateway appear only when patient data is in flight, and each line says why.
4. **Test the prompt.** Send the default message. Names and e-mail are removed before the model sees it, and "I do not want to cancel" is a reschedule. Press *Evaluate v1 vs v2*: prompt v1 misses two urgent messages, v2 misses none. Urgent messages are never auto-answered.

## Why it is built this way

- **Fault tolerance is shown, not claimed.** Each protection (signature check, de-duplication, retry, breaker, idempotency key) has a switch, and the summary says what breaks without it.
- **Reproducible.** The clock is simulated, so the same inputs give the same trace and nothing sleeps.
- **The code decides, the model words.** Classification of urgency is a rule; a model may only reword a template, and its text is dropped if it repeats removed personal data.
- **Cost decisions have reasons.** The planner prints the monthly figure by line item and the reason for each security or networking choice. Prices are illustrative list prices, not a quote.

## Run locally

```bash
cd projects/clinical-event-integration-gateway
./run.sh setup && ./run.sh serve    # http://127.0.0.1:8032
./run.sh test
```

## Technical details

- Python 3.11, FastAPI, pydantic, one static page, no build step. Container listens on `$PORT`, `GET /health`, writes nothing to disk.
- `gateway.py`: `t=<ts>,v1=<hmac-sha256>` signatures (300 s tolerance), event-id de-duplication, three attempts with 0/200/800 ms backoff, 400 ms timeout, breaker opens after four consecutive failures for 5 s, dead-letter list. REST `POST /api/run`; WebSocket `/ws/run` streams `trace` then `summary` messages.
- `cloud.py`: Cloud Run, Fargate and Container Apps profiles with compute, queue, egress, load balancer, NAT and security line items; regions multiply the fixed parts.
- `orchestrate.py`: redact, classify, template or model reply. Two prompt versions evaluated on ten labelled messages. With `LLM_GATEWAY_URL` set the reply wording can come from a hosted model; offline it uses templates.
